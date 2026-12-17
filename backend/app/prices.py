from datetime import date, datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from app.analytics import get_prices_date, to_source
from app.auth import current_user, database
from app.decks import find_deck

router = APIRouter(tags=["analytics"], dependencies=[Depends(current_user)])


def to_datetime(day):
    return datetime(day.year, day.month, day.day, tzinfo=timezone.utc)


async def get_first_date(db):
    first = await db.price_snapshots.find_one({}, {"date": 1}, sort=[("date", 1)])
    if first is None:
        return None
    return first["date"]


# el precio de cada carta cada dia, el del print mas barato
async def load_prices(card_ids, start, end, currency, db):
    cursor = await db.price_snapshots.aggregate([
        {"$match": {"card_id": {"$in": card_ids}, "date": {"$gte": to_datetime(start), "$lte": to_datetime(end)}}},
        {"$project": {"card_id": 1, "date": 1, "price": {"$min": f"$prints.{currency}"}}},
    ])
    prices = {}
    async for row in cursor:
        if row["price"] is None:
            continue
        card_id = row["card_id"]
        if card_id not in prices:
            prices[card_id] = {}
        prices[card_id][row["date"].date()] = row["price"]
    return prices


def get_days(prices):
    days = set()
    for card_prices in prices.values():
        days.update(card_prices)
    return sorted(days)


def get_missing_days(days, start, end):
    # los dias que no se hizo la carga
    missing = []
    day = start
    while day <= end:
        if day not in days:
            missing.append(day)
        day += timedelta(days=1)
    return missing


def get_history(quantities, prices, days):
    totals = {}
    estimated = {}
    for day in days:
        totals[day] = 0
        estimated[day] = 0

    for card_id, card_prices in prices.items():
        price = card_prices[min(card_prices)]
        for day in days:
            if day in card_prices:
                price = card_prices[day]
            else:
                # si ese dia no tiene precio usamos el ultimo que teniamos
                estimated[day] += 1
            totals[day] += price * quantities[card_id]

    history = []
    for day in days:
        history.append({"date": day, "price": round(totals[day], 2), "estimated": estimated[day]})
    return history


def get_change(history):
    if not history:
        return {"price": None, "change": None, "change_percent": None}
    first = history[0]["price"]
    last = history[-1]["price"]
    percent = None
    if first > 0:
        percent = round((last - first) / first * 100, 2)
    return {"price": last, "change": round(last - first, 2), "change_percent": percent}


async def get_cards(quantities, prices, db):
    # las cartas del mazo con su precio, y las que no tienen
    cards = []
    without_price = []
    async for card in db.cards.find({"_id": {"$in": list(quantities)}}, {"name": 1}):
        card_prices = prices.get(card["_id"])
        if card_prices is None:
            without_price.append(card["name"])
            continue
        first = card_prices[min(card_prices)]
        last = card_prices[max(card_prices)]
        cards.append({
            "id": card["_id"],
            "name": card["name"],
            "qty": quantities[card["_id"]],
            "price": last,
            "change": round(last - first, 2),
        })
    cards.sort(key=lambda card: (-card["price"], card["name"]))
    return cards, sorted(without_price)


@router.get("/decks/{deck_id}/price")
async def get_deck_price(
    deck_id: str,
    start: date | None = Query(None, alias="from"),
    end: date | None = Query(None, alias="to"),
    currency: Literal["usd", "eur"] = "usd",
    limit: int = Query(10, ge=1, le=100),
    user=Depends(current_user),
    db=Depends(database),
):
    if start and end and start > end:
        raise HTTPException(400, "la fecha de inicio es posterior a la final")
    deck = await find_deck(deck_id, user, db)

    quantities = {deck["commander_id"]: 1}
    for item in deck["cards"]:
        quantities[item["card_id"]] = item["qty"]

    meta = {"from": start, "to": end, "available_from": None, "available_to": None}
    prices = {}
    days = []
    missing_days = []
    first_date = await get_first_date(db)
    last_date = await get_prices_date(db)
    if first_date is not None:
        first_day = first_date.date()
        last_day = last_date.date()
        meta["available_from"] = first_day
        meta["available_to"] = last_day

        # fuera de estos dias no hay nada guardado
        if start is None or start < first_day:
            start = first_day
        if end is None or end > last_day:
            end = last_day
        prices = await load_prices(list(quantities), start, end, currency, db)
        days = get_days(prices)
        missing_days = get_missing_days(days, start, end)

    missing = []
    if not days:
        missing.append("scryfall")

    history = get_history(quantities, prices, days)
    cards, without_price = await get_cards(quantities, prices, db)
    return {
        "data": {
            "currency": currency,
            **get_change(history),
            "history": history,
            "cards": cards[:limit],
        },
        "meta": {
            **meta,
            "sources": [to_source("scryfall", last_date)],
            "missing": missing,
            "missing_days": missing_days,
            "without_price": without_price,
        },
    }
