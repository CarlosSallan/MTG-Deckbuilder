import asyncio
import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from pymongo.errors import OperationFailure

from app.auth import database, only_admin

logger = logging.getLogger("deckforge")

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(only_admin)])

# lo que da el plan gratis de atlas
LIMIT = 512 * 1024 * 1024
COLLECTIONS = {
    "cards": None,
    "price_snapshots": "date",
    "commanders": "date",
    "commander_recs": "date",
    "card_recs": "date",
    "decks": None,
    "users": None,
    "etl_runs": "started_at",
    "usage": "ts",
}


async def get_size(collection):
    try:
        async for row in await collection.aggregate([{"$collStats": {"storageStats": {}}}]):
            stats = row["storageStats"]
            return stats["size"] + stats["totalIndexSize"]
    except OperationFailure:
        # x si no existe la colecion
        pass
    return 0


async def get_collection(db, name, field):
    collection = db[name]
    row = {"name": name, "documents": await collection.estimated_document_count(), "oldest": None, "newest": None}
    row["size"] = await get_size(collection)
    if field:
        oldest = await collection.find_one({}, {field: 1}, sort=[(field, 1)])
        newest = await collection.find_one({}, {field: 1}, sort=[(field, -1)])
        if oldest is not None:
            row["oldest"] = oldest[field]
            row["newest"] = newest[field]
    return row


@router.get("/data")
async def get_data(db=Depends(database)):
    tasks = []
    for name, field in COLLECTIONS.items():
        tasks.append(get_collection(db, name, field))
    # las pedimos todas a la vez (x el delay)
    collections = await asyncio.gather(*tasks)
    stats = await db.command("dbStats")
    used = stats["dataSize"] + stats["indexSize"]
    return {"data": {"collections": collections, "used": used, "limit": LIMIT}}


def get_old_filter(days):
    return {"date": {"$lt": datetime.now(timezone.utc) - timedelta(days=days)}}


@router.get("/card-recs/old")
async def count_old_card_recs(days: int = Query(30, ge=1, le=365), db=Depends(database)):
    # para ver cuantas se borrarian antes de borrarlas
    old = await db.card_recs.count_documents(get_old_filter(days))
    total = await db.card_recs.count_documents({})
    return {"days": days, "old": old, "total": total}


@router.delete("/card-recs/old")
async def delete_old_card_recs(days: int = Query(30, ge=1, le=365), db=Depends(database)):
    # no se pierde nada, si alguien vuelve a pedir una carta se pide otra vez a edhrec
    result = await db.card_recs.delete_many(get_old_filter(days))
    data = {"days": days, "deleted": result.deleted_count}
    logger.info("Recomendaciones de cartas borradas", extra={"data": data})
    return data
