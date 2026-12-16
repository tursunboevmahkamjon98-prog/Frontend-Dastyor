"""Splits the real book library into <100MB chunks for GitHub.

Run this by hand, locally, whenever the book library folder changes (a book
added, replaced, or removed) -- it is not part of the deploy. It reads the
real library (grade-folders of PDFs/DOCX/etc., see book_library.py's own
docstring) and writes <100MB ``<name>.partNNN`` pieces under
``app/book_library_chunks/<grade>/``, safely under GitHub's 100MB hard
per-file limit. ``app/book_library_assemble.py`` puts them back together at
import time, wherever the backend actually runs.

Resumable: a file whose parts already sum to its exact size is left alone,
so re-running after adding a handful of new books only chunks the new ones.

Usage:
    python scripts/split_book_library.py "C:\\path\\to\\real\\library"
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

CHUNK = 90 * 1024 * 1024  # 90 MiB per part, safely under GitHub's 100MB limit
BUF = 4 * 1024 * 1024     # read/write in small blocks, not one big allocation


def split_library(src_root: Path, dst_root: Path) -> None:
    # Every subfolder, not just ones named "синф.../class.../grade..." --
    # "Умумӣ" (ungraded reference material: laws, plans, guides) is a
    # folder too, and book_library_assemble.py reassembles whatever
    # folder names it finds here, same as this one collects them.
    grades = [d for d in src_root.iterdir() if d.is_dir()]
    for src_dir in sorted(grades, key=lambda p: p.name):
        dst_dir = dst_root / src_dir.name
        dst_dir.mkdir(parents=True, exist_ok=True)
        for src_path in sorted(p for p in src_dir.iterdir() if p.is_file()):
            _split_one(src_path, dst_dir)


def _split_one(src_path: Path, dst_dir: Path) -> None:
    fname = src_path.name
    size = src_path.stat().st_size
    expected_parts = max(1, (size + CHUNK - 1) // CHUNK)

    existing = sorted(p for p in dst_dir.iterdir() if p.name.startswith(fname + ".part"))
    if len(existing) == expected_parts and sum(p.stat().st_size for p in existing) == size:
        return  # already split, identical size -- nothing to do

    for p in existing:
        p.unlink()

    if size == 0:
        (dst_dir / f"{fname}.part000").touch()
        return

    part_idx = 0
    remaining = CHUNK
    out = None
    try:
        with open(src_path, "rb") as f:
            while True:
                block = f.read(min(BUF, remaining))
                if not block:
                    break
                if out is None:
                    out = open(dst_dir / f"{fname}.part{part_idx:03d}", "wb")
                out.write(block)
                remaining -= len(block)
                if remaining == 0:
                    out.close()
                    out = None
                    part_idx += 1
                    remaining = CHUNK
    finally:
        if out is not None:
            out.close()
    print(f"{dst_dir.name}/{fname}: {size:,} bytes -> {part_idx + 1} part(s)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) != 2:
        print("Usage: python split_book_library.py <path to the real library>")
        raise SystemExit(1)
    src_root = Path(sys.argv[1])
    dst_root = Path(__file__).resolve().parent.parent / "app" / "book_library_chunks"
    split_library(src_root, dst_root)
