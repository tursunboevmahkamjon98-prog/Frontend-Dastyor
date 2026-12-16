"""One-time backfill: copies the filesystem-scanned public resources
catalog (book_library_assembled/) into the new library_resources table.

Run once, by hand, after the LibraryResource model exists (a plain
`create_all` on backend startup is enough to create the table -- no
Alembic in this project). Idempotent: a path already present in the table
is skipped, so re-running after adding more files to the folder only
inserts the new ones.

Usage (from backend/):
    python -m scripts.migrate_library_to_db
"""

from __future__ import annotations

import asyncio
import sys

from sqlalchemy import select

from app import book_library
from app.database import async_session, init_db
from app.models import LibraryResource


async def main() -> None:
    await init_db()

    records = book_library._records()  # noqa: SLF001 -- one-off script, same trust boundary
    root = book_library.LIBRARY_ROOT.expanduser().resolve()

    async with async_session() as db:
        existing = set((await db.execute(select(LibraryResource.storage_path))).scalars().all())

        inserted = 0
        for record in records:
            abs_path = str((root / record["relative_path"]).resolve())
            if abs_path in existing:
                continue
            # subject is stored as the SUBJECT_BUCKETS *slug* (e.g.
            # "mathematics"), not a display label -- it's only ever
            # compared against book_library.SUBJECT_BUCKETS.get(filter)
            # at query time, never shown to a user, so the slug the
            # filename already resolved to (record["buckets"]) is exactly
            # what belongs here. Reuses the same matching this file's
            # list_books() has always done -- no separate subject guess.
            buckets = record.get("buckets") or []
            db.add(LibraryResource(
                title=record["title"],
                category=record["category"],
                subject=buckets[0] if buckets else None,
                grade=record["grade_hint"],
                doc_type=record["doc_type"],
                extension=record["extension"],
                size_bytes=record["size_bytes"],
                storage_path=abs_path,
            ))
            inserted += 1
        await db.commit()

    print(f"Inserted {inserted} new row(s); {len(existing)} already present.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    asyncio.run(main())
