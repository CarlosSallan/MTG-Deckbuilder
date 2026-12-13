from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth import current_user, database
from app.cards import to_json

router = APIRouter(prefix="/commanders", tags=["commanders"], dependencies=[Depends(current_user)])


async def get_last_date(db):
    last = await db.commanders.find_one({}, sort=[("date", -1)])
    if last is None:
        raise HTTPException(404, "todavia no hay ranking, falta lanzar la etl de edhrec")
    return last["date"]


def to_commander(card, ranking):
    commander = to_json(card)
    commander["rank"] = ranking["rank"]
    commander["num_decks"] = ranking["num_decks"]
    return commander


@router.get("")
async def list_commanders(
    colors: str = Query("", pattern="^[WUBRGC]*$", max_length=6),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db=Depends(database),
):
    date = await get_last_date(db)
    ranking = {}
    async for row in db.commanders.find({"date": date}):
        ranking[row["commander_id"]] = row

    filters = {"_id": {"$in": list(ranking)}}
    if colors:
        filters["color_identity"] = {"$not": {"$elemMatch": {"$nin": list(colors)}}}
    commanders = []
    async for card in db.cards.find(filters):
        commanders.append(to_commander(card, ranking[card["_id"]]))
    commanders.sort(key=lambda commander: commander["rank"])

    # son solo 100, la pagina la cortamos aqui
    start = (page - 1) * limit
    return {
        "page": page,
        "limit": limit,
        "total": len(commanders),
        "date": date,
        "commanders": commanders[start : start + limit],
    }


@router.get("/{commander_id}")
async def get_commander(commander_id: str, db=Depends(database)):
    date = await get_last_date(db)
    row = await db.commanders.find_one({"commander_id": commander_id, "date": date})
    if row is None:
        raise HTTPException(404, "ese comandante no esta en el ranking")
    card = await db.cards.find_one({"_id": commander_id})
    commander = to_commander(card, row)
    commander["date"] = date
    return commander
