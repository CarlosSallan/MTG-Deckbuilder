import asyncio
import logging
from datetime import date, datetime, timedelta, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query
from pymongo.errors import PyMongoError

from app import security
from app.auth import database, only_admin

logger = logging.getLogger("deckforge")
router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(only_admin)])

SAVE_EVERY = 5
# si la base de datos no va no guardamos mas que estas
MAX_PENDING = 10000

# las peticiones que aun no se han guardado
pending = []


def get_user_id(request):
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    return security.read_access_token(header[7:])


def add(request, status, ms):
    if request.method == "OPTIONS" or len(pending) >= MAX_PENDING:
        return
    route = request.scope.get("route")
    path = "desconocida"
    if route is not None:
        path = route.path
    pending.append({
        "ts": datetime.now(timezone.utc),
        "user_id": get_user_id(request),
        "method": request.method,
        "route": path,
        "status": status,
        "ms": ms,
    })


async def save_pending(db):
    # las guardamos todas de golpe para no ir a atlas en cada peticion
    if not pending:
        return
    rows = pending.copy()
    pending.clear()
    try:
        await db.usage.insert_many(rows, ordered=False)
    except PyMongoError as e:
        logger.warning("No se ha podido guardar el uso: %s", type(e).__name__)


async def save_every(db):
    while True:
        await asyncio.sleep(SAVE_EVERY)
        await save_pending(db)


def to_datetime(day):
    return datetime(day.year, day.month, day.day, tzinfo=timezone.utc)


def get_filters(start, end):
    dates = {}
    if start:
        dates["$gte"] = to_datetime(start)
    if end:
        # el dia final entero
        dates["$lt"] = to_datetime(end) + timedelta(days=1)
    if not dates:
        return {}
    return {"ts": dates}


def to_row(group):
    errors = group["client_errors"] + group["server_errors"]
    return {
        "requests": group["requests"],
        "client_errors": group["client_errors"],
        "server_errors": group["server_errors"],
        "error_rate": round(errors / group["requests"], 4),
        "median_ms": round(group["ms"][0], 1),
        "p95_ms": round(group["ms"][1], 1),
    }


async def count(db, filters, key, limit=None):
    # cuantas peticiones, cuantas con error y cuanto tardan, por lo que diga key
    steps = [
        {"$match": filters},
        {"$group": {
            "_id": key,
            "requests": {"$sum": 1},
            "client_errors": {"$sum": {"$cond": [{"$and": [{"$gte": ["$status", 400]}, {"$lt": ["$status", 500]}]}, 1, 0]}},
            "server_errors": {"$sum": {"$cond": [{"$gte": ["$status", 500]}, 1, 0]}},
            "ms": {"$percentile": {"input": "$ms", "p": [0.5, 0.95], "method": "approximate"}},
        }},
        {"$sort": {"requests": -1, "_id": 1}},
    ]
    if limit:
        steps.append({"$limit": limit})
    cursor = await db.usage.aggregate(steps)
    groups = []
    async for group in cursor:
        groups.append(group)
    return groups


async def get_names(db, groups):
    ids = []
    for group in groups:
        if ObjectId.is_valid(group["_id"]):
            ids.append(ObjectId(group["_id"]))
    names = {}
    async for user in db.users.find({"_id": {"$in": ids}}, {"username": 1}):
        names[str(user["_id"])] = user["username"]
    return names


@router.get("/usage")
async def get_usage(
    start: date | None = Query(None, alias="from"),
    end: date | None = Query(None, alias="to"),
    limit: int = Query(20, ge=1, le=100),
    db=Depends(database),
):
    if start and end and start > end:
        raise HTTPException(400, "la fecha de inicio es posterior a la final")
    # para que salgan tambien las ultimas
    await save_pending(db)
    filters = get_filters(start, end)

    total = None
    for group in await count(db, filters, None):
        total = to_row(group)

    routes = []
    for group in await count(db, filters, {"method": "$method", "route": "$route"}, limit):
        routes.append({"method": group["_id"]["method"], "route": group["_id"]["route"], **to_row(group)})

    # sin sesion no hay usuario
    users = []
    groups = await count(db, {**filters, "user_id": {"$ne": None}}, "$user_id", limit)
    names = await get_names(db, groups)
    for group in groups:
        users.append({"user_id": group["_id"], "username": names.get(group["_id"]), **to_row(group)})

    days = []
    day = {"$dateTrunc": {"date": "$ts", "unit": "day"}}
    for group in await count(db, filters, day):
        days.append({"date": group["_id"].date(), **to_row(group)})
    days.sort(key=lambda row: row["date"])

    return {
        "data": {"total": total, "routes": routes, "users": users, "days": days},
        "meta": {"from": start, "to": end, "limit": limit},
    }
