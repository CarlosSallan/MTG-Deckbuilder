import asyncio
import logging
from datetime import datetime, timezone

from pymongo.errors import PyMongoError

from app.etl import runs

logger = logging.getLogger("deckforge")

START_HOUR = 11
CHECK_EVERY = 30 * 60


async def run_today(db, now):
    start = now.replace(hour=START_HOUR, minute=0, second=0, microsecond=0)
    if now < start:
        return

    # primero scryfall, que edhrec necesita las cartas
    for source in ["scryfall", "edhrec"]:
        # si ha fallado se vuelve a intentar en la siguiente vuelta
        done = await db.etl_runs.find_one(
            {"source": source, "started_at": {"$gte": start}, "status": {"$ne": "failed"}}
        )
        if done is not None:
            continue

        run_id = await runs.start_run(db, source)
        if run_id is not None:
            logger.info("Carga diaria de %s", source)
            await runs.running[source]


async def run_every_day(db):
    # cada 30min revisamos si se ha ejecutado hoy
    while True:
        try:
            await run_today(db, datetime.now(timezone.utc))
        except PyMongoError as e:
            logger.warning("No se ha podido hacer la carga diaria: %s", type(e).__name__)
        await asyncio.sleep(CHECK_EVERY)
