import asyncio
import logging
import uuid
from datetime import datetime, timezone

from pymongo.errors import PyMongoError

from app.etl import edhrec, on_demand, scryfall
from app.etl.client import SourceError

logger = logging.getLogger("deckforge")

ETLS = {"scryfall": scryfall.run, "edhrec": edhrec.run, "edhrec_on_demand": on_demand.run}

# las que estan en marcha ahora
running = {}
# lo que lleva cada una que esta en marcha, para WatchRun
progress = {}


async def start_run(db, source, request_key=""):
    # lanza la etl en segundo plano
    if source in running:
        return None
    running[source] = None

    run = {
        "_id": uuid.uuid4().hex,
        "source": source,
        "status": "running",
        "started_at": datetime.now(timezone.utc),
        "finished_at": None,
        "fetched": 0,
        "stored": 0,
        "errors": [],
    }
    # sin clave no se guarda
    if request_key:
        run["request_key"] = request_key
    try:
        await db.etl_runs.insert_one(run)
    except PyMongoError:
        del running[source]
        raise

    running[source] = asyncio.create_task(execute(db, run["_id"], source))
    return run["_id"]


async def execute(db, run_id, source):
    result = {"fetched": 0, "stored": 0, "errors": []}
    progress[run_id] = result
    try:
        await ETLS[source](db, result)
        if result["errors"]:
            status = "partial"
        else:
            status = "ok"
    except SourceError as e:
        status = "failed"
        result["errors"].append(str(e))
    except Exception as e:
        # pase lo que pase la api tiene que seguir
        status = "failed"
        result["errors"].append(type(e).__name__)
        logger.exception("Fallo en la etl de %s", source)

    result["status"] = status
    result["finished_at"] = datetime.now(timezone.utc)
    try:
        await db.etl_runs.update_one({"_id": run_id}, {"$set": result})
    except PyMongoError as e:
        logger.error("error en ejecucion %s: %s", run_id, type(e).__name__)
    # despues de guardarla, asi WatchRun la encuentra en la base de datos
    del progress[run_id]
    del running[source]

    data = {"run_id": run_id, "source": source, "status": status, "stored": result["stored"]}
    logger.info("ETL terminada", extra={"data": data})


async def close_old_runs(db):
    # para quitar el error si cerramos la api medio proceso 
    changes = {"status": "failed", "errors": ["la api se reinicio"], "finished_at": datetime.now(timezone.utc)}
    await db.etl_runs.update_many({"status": "running"}, {"$set": changes})


async def get_sources(db):
    # para ver como fue la ultima etl de cada fuente
    sources = {}
    for source in ["scryfall", "edhrec"]:
        last = await db.etl_runs.find_one(
            {"source": source, "status": {"$ne": "running"}}, sort=[("started_at", -1)]
        )
        good = await db.etl_runs.find_one(
            {"source": source, "status": {"$in": ["ok", "partial"]}}, sort=[("started_at", -1)]
        )

        state = {"status": "never run", "last_success": None, "last_error": None}
        if last is not None:
            state["status"] = last["status"]
            if last["errors"]:
                state["last_error"] = last["errors"][-1]
        if good is not None:
            state["last_success"] = good["finished_at"]
        sources[source] = state
    return sources
