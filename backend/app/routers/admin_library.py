"""Admin CRUD for the public, no-login "Elektron manbalar" catalog
(library_resources table). Separate from app.book_library's filesystem
catalog -- that one still backs the teacher's AI-generation book picker
and is untouched by this router."""

import os
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import book_library
from app.auth import get_current_admin
from app.database import get_db
from app.library_sync import is_shipped_library_path
from app.models import LibraryResource, User

router = APIRouter(prefix="/api/admin/library", tags=["admin-library"])

UPLOAD_DIR = Path(os.path.dirname(__file__)) / ".." / ".." / "uploads" / "library"
MAX_UPLOAD_BYTES = 200 * 1024 * 1024  # covers the largest real file seen so far (~144MB) with headroom


def _out(row: LibraryResource) -> dict:
    return {
        "id": row.id,
        "title": row.title,
        "category": row.category,
        "subject": row.subject,
        "grade": row.grade,
        "doc_type": row.doc_type,
        "extension": row.extension,
        "size_bytes": row.size_bytes,
        "is_published": row.is_published,
        "created_at": row.created_at.isoformat(),
    }


@router.get("")
async def list_library_resources(
    q: str | None = None,
    category: str | None = None,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    del admin
    stmt = select(LibraryResource).order_by(LibraryResource.created_at.desc())
    if category:
        stmt = stmt.where(LibraryResource.category == category)
    if q:
        stmt = stmt.where(LibraryResource.title.ilike(f"%{q.strip()}%"))
    rows = (await db.execute(stmt)).scalars().all()
    return [_out(row) for row in rows]


@router.post("")
async def create_library_resource(
    file: UploadFile = File(...),
    title: str = Form(...),
    category: str = Form(...),
    subject: str | None = Form(None),
    grade: str | None = Form(None),
    doc_type: str | None = Form(None),
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    del admin
    if category not in ("book", "other"):
        raise HTTPException(status_code=400, detail="invalid_category")

    ext = Path(file.filename or "").suffix.lower()
    if ext not in book_library.SUPPORTED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="unsupported_file_type")

    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="file_too_large")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}{ext}"
    dest = UPLOAD_DIR / filename
    dest.write_bytes(content)

    # Stored as the SUBJECT_BUCKETS *slug* (e.g. "mathematics"), matching
    # what the migrated filesystem-era rows already use and what the
    # public /public/books filter compares against -- never the raw
    # display label the admin form sends.
    subject_bucket = book_library.SUBJECT_BUCKETS.get(subject.strip()) if subject else None
    # Stored as the bare number ("5"), same as the migrated rows' grade
    # (extracted from "Синфи 5"-style folder names) -- the public filter
    # compares against this exact form, not the dropdown's full "5 класс".
    grade_number = book_library.requested_grade_number(grade.strip()) if grade else None

    row = LibraryResource(
        title=title.strip(),
        category=category,
        subject=subject_bucket,
        grade=grade_number,
        doc_type=doc_type.strip() if doc_type else None,
        extension=ext.lstrip("."),
        size_bytes=len(content),
        storage_path=str(dest.resolve()),
    )
    db.add(row)
    await db.commit()
    return _out(row)


class LibraryResourceUpdate(BaseModel):
    title: str | None = None
    category: str | None = None
    subject: str | None = None
    grade: str | None = None
    doc_type: str | None = None
    is_published: bool | None = None


async def _get_or_404(db: AsyncSession, resource_id: str) -> LibraryResource:
    row = await db.get(LibraryResource, resource_id)
    if row is None:
        raise HTTPException(status_code=404, detail="not_found")
    return row


@router.put("/{resource_id}")
async def update_library_resource(
    resource_id: str,
    data: LibraryResourceUpdate,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    del admin
    row = await _get_or_404(db, resource_id)
    if data.category is not None and data.category not in ("book", "other"):
        raise HTTPException(status_code=400, detail="invalid_category")
    if data.subject is not None:
        # Same label -> SUBJECT_BUCKETS slug conversion as create_library_resource.
        row.subject = book_library.SUBJECT_BUCKETS.get(data.subject.strip()) if data.subject else None
    if data.grade is not None:
        # Same bare-number normalization as create_library_resource.
        row.grade = book_library.requested_grade_number(data.grade.strip()) if data.grade else None
    for field in ("title", "category", "doc_type", "is_published"):
        value = getattr(data, field)
        if value is not None:
            setattr(row, field, value.strip() if isinstance(value, str) else value)
    await db.commit()
    return _out(row)


@router.delete("/{resource_id}")
async def delete_library_resource(
    resource_id: str,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    del admin
    row = await _get_or_404(db, resource_id)
    if is_shipped_library_path(row.storage_path):
        # A git-shipped book: its file is rebuilt from book_library_chunks/
        # on every boot (and the AI book picker reads it), and the boot-time
        # sync would re-insert a deleted row. Hiding it is the only removal
        # that sticks; the row stays as the marker that keeps it hidden.
        row.is_published = False
        await db.commit()
        return {"deleted": True, "hidden_only": True}
    for path_str in (row.storage_path, row.cover_path):
        if not path_str:
            continue
        try:
            Path(path_str).unlink(missing_ok=True)
        except OSError:
            pass  # best-effort -- the DB row is the source of truth, a stray file isn't worth failing the request over
    await db.delete(row)
    await db.commit()
    return {"deleted": True}
