import asyncio
import re
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth import current_user, database
from app.search import contains, only_colors, parse_search

router = APIRouter(prefix="/cards", tags=["cards"], dependencies=[Depends(current_user)])


SORTS = {
    "name": {"name": 1},
    "cmc": {"cmc": 1, "name": 1},
    "price_usd": {"price_usd": -1, "name": 1},
    "price_eur": {"price_eur": -1, "name": 1},
    # las que no tienen puesto van al final
    "popularity": {"no_rank": 1, "edhrec_rank": 1, "name": 1},
}


def to_json(card):
    card["id"] = card.pop("_id")
    # son muchas y solo sirven para buscar
    card.pop("art_tags", None)
    return card


async def get_page(filters, sort, page, limit, db):
    cursor = await db.cards.aggregate([
        {"$match": filters},
        {"$addFields": {"no_rank": {"$eq": ["$edhrec_rank", None]}}},
        {"$sort": SORTS[sort]},
        {"$skip": (page - 1) * limit},
        {"$limit": limit},
        {"$unset": "no_rank"},
    ])
    cards = []
    async for card in cursor:
        cards.append(to_json(card))
    return cards


@router.get("/search")
async def search(
    q: str = Query("", max_length=300),
    colors: str = Query("", pattern="^[WUBRGC]*$", max_length=6),
    type: str = Query("", max_length=50),
    cmc_max: float | None = Query(None, ge=0),
    sort: Literal["name", "cmc", "price_usd", "price_eur", "popularity"] = "name",
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db=Depends(database),
):
    filters = {"commander_legality": "legal"}
    if type:
        filters["type_line"] = contains(type)
    if cmc_max is not None:
        filters["cmc"] = {"$lte": cmc_max}
    if colors:
        # C es incoloro
        filters.update(only_colors("color_identity", list(colors)))

    ignored = []
    if q.strip():
        condition, ignored = parse_search(q)
        if condition is None:
            # no hemos entendido nada, mejor nada que todas las cartas
            return {"page": page, "limit": limit, "total": 0, "ignored": ignored, "cards": []}
        filters = {"$and": [filters, condition]}

    total, cards = await asyncio.gather(
        db.cards.count_documents(filters),
        get_page(filters, sort, page, limit, db),
    )
    return {"page": page, "limit": limit, "total": total, "ignored": ignored, "cards": cards}


@router.get("/autocomplete")
async def autocomplete(q: str = Query(min_length=2, max_length=100), db=Depends(database)):
    filters = {"commander_legality": "legal", "name": {"$regex": "^" + re.escape(q), "$options": "i"}}
    cards = []
    async for card in db.cards.find(filters, {"name": 1}).sort("name", 1).limit(10):
        cards.append(to_json(card))
    return {"cards": cards}


@router.get("/{card_id}")
async def get_card(card_id: str, db=Depends(database)):
    card = await db.cards.find_one({"_id": card_id})
    if card is None:
        raise HTTPException(404, "la carta no existe")
    return to_json(card)
