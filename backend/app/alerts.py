from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Query

from app.analytics import get_prices_date, to_source
from app.auth import current_user, database
from app.prices import load_prices

router = APIRouter(prefix="/analytics", tags=["analytics"], dependencies=[Depends(current_user)])

# las de centimos suben un 100% por nada
MIN_PRICE = 1


async def get_deck_cards(user, db):
    # buscar carta en mazos del user
    decks = {}
    async for deck in db.decks.find({"owner_id": user["_id"]}):
        ids = [deck["commander_id"]]
        for item in deck["cards"]:
            ids.append(item["card_id"])
        for card_id in ids:
            if card_id not in decks:
                decks[card_id] = []
            decks[card_id].append({"id": str(deck["_id"]), "name": deck["name"]})
    return decks


async def get_compare_day(db, last_day, days):
    # el primer dia guardado desde hace days dias
    since = last_day - timedelta(days=days)
    filters = {"date": {"$gte": since, "$lt": last_day}}
    first = await db.price_snapshots.find_one(filters, {"date": 1}, sort=[("date", 1)])
    if first is None:
        return None
    return first["date"]


def get_price_alert(prices, old_day, new_day, threshold):
    old = prices.get(old_day)
    new = prices.get(new_day)
    if old is None or new is None:
        return None
    if max(old, new) < MIN_PRICE:
        return None
    change = round((new - old) / old * 100, 2)
    if abs(change) < threshold:
        return None
    kind = "price_down"
    if change > 0:
        kind = "price_up"
    return {"type": kind, "old_price": old, "new_price": new, "change_percent": change}


@router.get("/alerts")
async def get_alerts(
    days: int = Query(7, ge=1, le=60),
    threshold: float = Query(20, gt=0, le=1000),
    currency: Literal["usd", "eur"] = "usd",
    user=Depends(current_user),
    db=Depends(database),
):
    decks = await get_deck_cards(user, db)
    fields = {"name": 1, "image_small": 1, "commander_legality": 1}
    cards = {}
    async for card in db.cards.find({"_id": {"$in": list(decks)}}, fields):
        cards[card["_id"]] = card

    alerts = []
    # las que han prohibido despues de meterlas en el mazo
    for card in cards.values():
        if card["commander_legality"] == "banned":
            alerts.append({"type": "banned", "card_id": card["_id"]})

    last_date = await get_prices_date(db)
    old_date = None
    if last_date is not None:
        old_date = await get_compare_day(db, last_date, days)
    if old_date is not None:
        prices = await load_prices(list(cards), old_date.date(), last_date.date(), currency, db)
        for card_id, card_prices in prices.items():
            alert = get_price_alert(card_prices, old_date.date(), last_date.date(), threshold)
            if alert is not None:
                alert["card_id"] = card_id
                alerts.append(alert)

    for alert in alerts:
        card = cards[alert.pop("card_id")]
        alert["card"] = {"id": card["_id"], "name": card["name"], "image_small": card["image_small"]}
        alert["decks"] = decks[card["_id"]]
    # primero las prohibidas y luego lo que mas ha cambiado
    alerts.sort(key=lambda alert: (alert["type"] != "banned", -abs(alert.get("change_percent", 0))))

    missing = []
    if old_date is None:
        missing.append("scryfall")
    return {
        "data": alerts,
        "meta": {
            "days": days,
            "threshold": threshold,
            "currency": currency,
            "compared_from": old_date,
            "compared_to": last_date,
            "sources": [to_source("scryfall", last_date)],
            "missing": missing,
        },
    }
