"""Manual run of the library_resources sync (local dev).

The real logic lives in app/library_sync.py and runs on every backend boot;
this is only a convenience for syncing without restarting the server.

Usage (from backend/):
    python -m scripts.migrate_library_to_db
"""

from __future__ import annotations

import asyncio
import sys

from app.database import async_session, init_db
from app.library_sync import sync_library_resources


async def main() -> None:
    await init_db()
    async with async_session() as db:
        stats = await sync_library_resources(db)
    print(f"library_resources sync: {stats}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    asyncio.run(main())
