"""Pre-extracts (OCR included) every resolvable library book on THIS machine
and commits the result to git, so the production server never has to run a
live OCR pass at all -- a weak VPS doing that itself is slow enough that a
reverse proxy in front of it gives up before the request comes back (seen
for a fully-scanned grade-7 English textbook).

Writes one JSON file per book to app/book_extraction_seed/ (git-tracked,
unlike the runtime .cache/ dir). book_library.extract() checks that
directory as a fallback when nothing is cached yet, and mirrors a hit into
the runtime cache too -- so a seeded book is instant on its very first real
selection, anywhere.

Usage:
  .venv/Scripts/python.exe scripts/seed_book_cache.py [--limit N]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import book_library


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    book_library._SEED_CACHE_DIR.mkdir(parents=True, exist_ok=True)

    books = book_library.resolvable_books()
    items = list(books.values())
    if args.limit:
        items = items[:args.limit]
    print(f"Resolvable books: {len(books)}; seeding {len(items)}")

    ok, skipped, failed = 0, 0, 0
    t0 = time.time()
    for i, record in enumerate(items, 1):
        seed_path = book_library._SEED_CACHE_DIR / f"{record['id']}.json"
        if seed_path.exists():
            skipped += 1
            print(f"  [{i}/{len(items)}] already seeded: {record['relative_path']}")
            continue
        t1 = time.time()
        try:
            extracted = book_library.extract(record["id"])
        except Exception as exc:
            print(f"  [{i}/{len(items)}] FAILED {record['relative_path']}: {exc}")
            failed += 1
            continue
        payload = {k: v for k, v in extracted.items() if k != "_source_mtime"}
        seed_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        ok += 1
        print(f"  [{i}/{len(items)}] {record['relative_path']} -> {extracted['page_count']} pages "
              f"({time.time() - t1:.1f}s)")
    print(f"Done: {ok} seeded, {skipped} already seeded, {failed} failed, {time.time() - t0:.1f}s total")


if __name__ == "__main__":
    main()
