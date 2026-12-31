"""Independent persistent scheduler worker.

Runs APScheduler backed by SQLAlchemyJobStore (PostgreSQL in Docker), plus the
recovery tick that re-queues missed JobExecution rows. Safe to run as a single
replica alongside multiple API processes.
"""
from __future__ import annotations

import asyncio
import logging

from app.db.session import init_db, async_engine
from app.scheduler.engine import start_scheduler

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("kanso.worker")


async def main() -> None:
    await init_db()
    start_scheduler()
    log.info("Kanso persistent scheduler worker started")
    try:
        while True:
            await asyncio.sleep(3600)
    finally:
        await async_engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
