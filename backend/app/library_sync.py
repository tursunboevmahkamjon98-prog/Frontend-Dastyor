"""Keeps the library_resources table in step with the git-shipped book library.

The server is only ever redeployed via `git pull && docker compose up -d
--build`, so there is no step where someone could run a one-off script by
hand: every boot calls sync_library_resources() instead. It lives in app/
(not scripts/) because the backend Dockerfile copies only app/ into the
image -- when this was imported from scripts/, the import failed inside the
container, the error was swallowed as a warning, and production's public
catalog stayed empty.

What it does, and deliberately does not do:
- inserts a row for every library file that has none yet;
- deletes rows whose file is no longer part of the shipped library (removed
  from book_library_chunks/ in git) -- only rows under LIBRARY_ROOT, never
  admin uploads, which live in uploads/library/;
- fills subject on rows that have none, when the filename now resolves to
  one (keyword fixes reach existing rows that way);
- replaces a title that is still the raw filename-derived one with its
  cleaned display form (book_library.clean_title) -- a title an admin
  edited no longer equals the raw form, so it is left alone;
- never overwrites a field an admin may have edited (title, grade,
  category, doc_type, is_published, a non-empty subject).
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import book_library
from app.logger import get_logger
from app.models import LibraryResource

logger = get_logger(__name__)


def is_shipped_library_path(storage_path: str) -> bool:
    """True for a row backed by the git-shipped library (as opposed to an
    admin upload). Such a file is rebuilt from git on every boot, so
    deleting it from disk achieves nothing."""
    root = str(book_library.LIBRARY_ROOT.expanduser().resolve())
    return storage_path.startswith(root + os.sep)


async def sync_library_resources(db: AsyncSession) -> dict[str, int]:
    records = book_library._records()  # noqa: SLF001 -- same trust boundary as book_library itself
    root = book_library.LIBRARY_ROOT.expanduser().resolve()
    stats = {"inserted": 0, "removed": 0, "subject_filled": 0, "title_cleaned": 0}
    if not records:
        # Library folder missing or failed to assemble: never treat that as
        # "every book was deleted" and wipe the table.
        logger.warning(f"library sync skipped: no files found under {root}")
        return stats

    rows = (await db.execute(select(LibraryResource))).scalars().all()
    by_path = {row.storage_path: row for row in rows}
    current: set[str] = set()

    for record in records:
        abs_path = str((root / record["relative_path"]).resolve())
        current.add(abs_path)
        buckets = record.get("buckets") or []
        row = by_path.get(abs_path)
        if row is None:
            # subject is stored as the SUBJECT_BUCKETS slug (e.g.
            # "mathematics") -- it is only compared against
            # SUBJECT_BUCKETS.get(filter) at query time, and mapped back to
            # a label for display (materials._SUBJECT_LABEL_BY_SLUG).
            db.add(LibraryResource(
                title=book_library.clean_title(record["title"]),
                category=record["category"],
                subject=buckets[0] if buckets else None,
                grade=record["grade_hint"],
                doc_type=record["doc_type"],
                extension=record["extension"],
                size_bytes=record["size_bytes"],
                storage_path=abs_path,
            ))
            stats["inserted"] += 1
            continue
        if row.subject is None and buckets:
            row.subject = buckets[0]
            stats["subject_filled"] += 1
        if row.title == record["title"]:
            cleaned = book_library.clean_title(record["title"])
            if cleaned != row.title:
                row.title = cleaned
                stats["title_cleaned"] += 1

    for row in rows:
        if is_shipped_library_path(row.storage_path) and row.storage_path not in current:
            if row.cover_path:
                try:
                    os.unlink(row.cover_path)
                except OSError:
                    pass
            await db.delete(row)
            stats["removed"] += 1

    await db.commit()
    return stats


# Persisted across redeploys: /app/.cache is the backend_book_cache volume.
COVER_CACHE_DIR = Path(__file__).resolve().parent.parent / ".cache" / "library_covers"

# Rendering a scanned textbook's first page is CPU-heavy. The public
# catalog page asks for ~50 covers at once, and unbounded, those renders
# starved the whole backend (even /api/health stopped answering). Two at a
# time keeps the page filling in while every other request stays fast.
_COVER_RENDER_SEM = asyncio.Semaphore(2)


async def ensure_cover(db: AsyncSession, row: LibraryResource) -> Path | None:
    """The row's cover JPEG, rendering and recording it on first use.
    None for a non-PDF or a PDF that will not render."""
    if row.extension != "pdf":
        return None
    if row.cover_path and Path(row.cover_path).is_file():
        return Path(row.cover_path)
    dest = COVER_CACHE_DIR / f"{row.id}.jpg"
    async with _COVER_RENDER_SEM:
        if not dest.is_file():
            ok = await asyncio.to_thread(book_library.render_cover, Path(row.storage_path), dest)
            if not ok:
                return None
    row.cover_path = str(dest)
    await db.commit()
    return dest


async def warm_covers_in_background() -> None:
    """Render every missing catalog cover ahead of the first visitor, one
    at a time, so the public page never has to render them on demand."""
    from app.database import async_session

    try:
        async with async_session() as db:
            rows = (await db.execute(
                select(LibraryResource).where(
                    LibraryResource.extension == "pdf",
                    LibraryResource.is_published.is_(True),
                )
            )).scalars().all()
            missing = [r for r in rows if not (r.cover_path and Path(r.cover_path).is_file())]
            done = 0
            for row in missing:
                if await ensure_cover(db, row) is not None:
                    done += 1
        if missing:
            logger.info(f"library cover warm-up: {done} of {len(missing)} rendered")
    except Exception as e:
        logger.warning(f"library cover warm-up stopped: {e}")
