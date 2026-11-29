"""Reassembles the school textbook library from git-committed chunks.

GitHub rejects any file over 100MB, and several scanned textbooks are far
larger than that. ``scripts/split_book_library.py`` (run once, locally, not
part of the deploy) splits every file under the real library into <100MB
``<name>.partNNN`` pieces, committed under ``book_library_chunks/``. This
module puts them back together into whole files on whatever machine runs the
backend, so that machine never has to receive the originals any other way
than ``git pull``.

Deliberately triggered at import time (see the bottom of ``book_library.py``),
not from a deploy script or Dockerfile step: that keeps the one documented
deploy command (``git pull && docker compose up -d --build``) the only thing
anyone has to remember. Safe to run on every boot -- ``_is_already_assembled``
makes every boot after the first a handful of cheap ``stat`` calls, not 5GB of
disk I/O.
"""

from __future__ import annotations

import re
from pathlib import Path

_PART_RE = re.compile(r"^(?P<name>.+)\.part(?P<index>\d+)$")


def _grouped_parts(chunk_dir: Path) -> dict[str, list[Path]]:
    groups: dict[str, list[Path]] = {}
    for entry in chunk_dir.iterdir():
        if not entry.is_file():
            continue
        m = _PART_RE.match(entry.name)
        if not m:
            continue
        groups.setdefault(m.group("name"), []).append(entry)
    for parts in groups.values():
        parts.sort(key=lambda p: int(_PART_RE.match(p.name).group("index")))
    return groups


def _is_already_assembled(target: Path, parts: list[Path]) -> bool:
    if not target.exists():
        return False
    expected = sum(p.stat().st_size for p in parts)
    return target.stat().st_size == expected


def assemble(chunks_dir: Path, target_dir: Path) -> int:
    """Rebuild every chunked file under ``chunks_dir`` into ``target_dir``,
    preserving its grade-folder layout. Returns how many files it (re)wrote.
    """
    if not chunks_dir.is_dir():
        return 0

    written = 0
    for grade_dir in sorted(p for p in chunks_dir.iterdir() if p.is_dir()):
        groups = _grouped_parts(grade_dir)
        if not groups:
            continue
        out_dir = target_dir / grade_dir.name
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, parts in groups.items():
            target = out_dir / name
            if _is_already_assembled(target, parts):
                continue
            tmp = target.with_suffix(target.suffix + ".tmp")
            with open(tmp, "wb") as out:
                for part in parts:
                    out.write(part.read_bytes())
            tmp.replace(target)
            written += 1
    return written
