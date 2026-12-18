import math
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from app.analytics import get_prices_date, to_source
from app.auth import current_user, database
from app.decks import find_card
from app.prices import get_missing_days, load_prices, to_datetime
from app.search import only_colors

router = APIRouter(prefix="/analytics", tags=["analytics"], dependencies=[Depends(current_user)])

SORTS = ["rank", "rising", "falling"]


def check_dates(start, end):
    if start and end and start > end:
        raise HTTPException(400, "la fecha de inicio es posterior a la final")


def pick_days(days, start, end):
    # los dias guardados que caen entre las dos fechas
    picked = []
    for day in days:
        if start and day < start:
            continue
        if end and day > end:
            continue
        picked.append(day)
    return picked


def pearson(xs, ys):
    # de -1 a 1, con menos de 3 puntos no dice nada
    n = len(xs)
    if n < 3:
        return None
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    cov = 0
    var_x = 0
    var_y = 0
    for x, y in zip(xs, ys):
        cov += (x - mean_x) * (y - mean_y)
        var_x += (x - mean_x) ** 2
        var_y += (y - mean_y) ** 2
    if var_x == 0 or var_y == 0:
        return None
    return round(cov / math.sqrt(var_x * var_y), 3)


def get_percent(first, last):
    if first is None or last is None:
        return None
    if first == 0:
        return None
    return round((last - first) / first * 100, 2)


def get_correlation(pairs):
    xs = []
    ys = []
    for x, y in pairs:
        if x is not None and y is not None:
            xs.append(x)
            ys.append(y)
    return {"r": pearson(xs, ys), "n": len(xs)}


async def get_days(collection):
    days = []
    for value in await collection.distinct("date"):
        days.append(value.date())
    return sorted(days)


def to_dates(days):
    dates = []
    for day in days:
        dates.append(to_datetime(day))
    return dates


def get_meta(start, end, saved_days, days):
    meta = {"from": start, "to": end, "available_from": None, "available_to": None, "missing_days": []}
    if saved_days:
        meta["available_from"] = saved_days[0]
        meta["available_to"] = saved_days[-1]
    if days:
        meta["missing_days"] = get_missing_days(days, days[0], days[-1])
    return meta


async def get_sources(db, saved_days):
    edhrec_date = None
    if saved_days:
        edhrec_date = to_datetime(saved_days[-1])
    return [to_source("edhrec", edhrec_date), to_source("scryfall", await get_prices_date(db))]


def get_trend(card, ranking, prices):
    days = sorted(ranking)
    first = ranking[days[0]]
    last = ranking[days[-1]]
    last_price = None
    price_change = None
    if prices:
        last_price = prices[max(prices)]
    # con un solo dia no hay cambio
    if len(prices) > 1:
        price_change = get_percent(prices[min(prices)], last_price)
    decks_change = None
    if len(days) > 1:
        decks_change = get_percent(first["num_decks"], last["num_decks"])

    history = []
    for day in days:
        history.append({
            "date": day,
            "rank": ranking[day]["rank"],
            "num_decks": ranking[day]["num_decks"],
            "price": prices.get(day),
        })
    return {
        "id": card["_id"],
        "name": card["name"],
        "image_small": card["image_small"],
        "color_identity": card["color_identity"],
        "rank": last["rank"],
        # si sube de puesto es positivo
        "rank_change": first["rank"] - last["rank"],
        "num_decks": last["num_decks"],
        "decks_change_percent": decks_change,
        "price": last_price,
        "price_change_percent": price_change,
        "history": history,
    }


def sort_trends(trends, sort):
    if sort == "rising":
        trends.sort(key=lambda trend: (-trend["rank_change"], trend["rank"]))
    elif sort == "falling":
        trends.sort(key=lambda trend: (trend["rank_change"], trend["rank"]))
    else:
        trends.sort(key=lambda trend: trend["rank"])


@router.get("/commanders/trends")
async def get_commander_trends(
    colors: str = Query("", pattern="^[WUBRGC]*$", max_length=6),
    start: date | None = Query(None, alias="from"),
    end: date | None = Query(None, alias="to"),
    sort: Literal["rank", "rising", "falling"] = "rank",
    currency: Literal["usd", "eur"] = "usd",
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db=Depends(database),
):
    check_dates(start, end)
    saved_days = await get_days(db.commanders)
    days = pick_days(saved_days, start, end)

    # el puesto de cada comandante cada dia
    rankings = {}
    if days:
        filters = {"date": {"$in": to_dates(days)}}
        async for row in db.commanders.find(filters):
            if row["commander_id"] not in rankings:
                rankings[row["commander_id"]] = {}
            rankings[row["commander_id"]][row["date"].date()] = row

    # los que estan en el ultimo ranking
    current = []
    for commander_id, ranking in rankings.items():
        if days[-1] in ranking:
            current.append(commander_id)

    filters = {"_id": {"$in": current}}
    if colors:
        filters.update(only_colors("color_identity", list(colors)))
    fields = {"name": 1, "image_small": 1, "color_identity": 1}
    cards = []
    async for card in db.cards.find(filters, fields):
        cards.append(card)

    ids = []
    for card in cards:
        ids.append(card["_id"])
    prices = {}
    if days:
        prices = await load_prices(ids, days[0], days[-1], currency, db)

    trends = []
    for card in cards:
        trends.append(get_trend(card, rankings[card["_id"]], prices.get(card["_id"], {})))
    sort_trends(trends, sort)

    popularity = []
    changes = []
    for trend in trends:
        popularity.append((trend["num_decks"], trend["price"]))
        changes.append((trend["decks_change_percent"], trend["price_change_percent"]))

    missing = []
    if not days:
        missing.append("edhrec")
    if not prices:
        missing.append("scryfall")

    first = (page - 1) * limit
    return {
        "data": {
            "currency": currency,
            "correlation": {
                "decks_vs_price": get_correlation(popularity),
                "decks_change_vs_price_change": get_correlation(changes),
            },
            "commanders": trends[first : first + limit],
        },
        "meta": {
            "page": page,
            "limit": limit,
            "total": len(trends),
            **get_meta(start, end, saved_days, days),
            "sources": await get_sources(db, saved_days),
            "missing": missing,
        },
    }


async def load_popularity(card_id, days, db):
    # en cuantos comandantes de los guardados sale la carta cada dia
    dates = to_dates(days)
    totals = {}
    cursor = await db.commander_recs.aggregate([
        {"$match": {"date": {"$in": dates}}},
        {"$group": {"_id": "$date", "commanders": {"$sum": 1}}},
    ])
    async for row in cursor:
        totals[row["_id"].date()] = row["commanders"]

    popularity = {}
    cursor = await db.commander_recs.aggregate([
        {"$match": {"date": {"$in": dates}, "cards.card_id": card_id}},
        {"$unwind": "$cards"},
        {"$match": {"cards.card_id": card_id}},
        {"$group": {
            "_id": "$date",
            "commanders": {"$sum": 1},
            "num_decks": {"$sum": "$cards.num_decks"},
            "inclusion": {"$avg": "$cards.inclusion"},
        }},
    ])
    async for row in cursor:
        popularity[row["_id"].date()] = row
    return totals, popularity


@router.get("/cards/{card_id}/trend")
async def get_card_trend(
    card_id: str,
    start: date | None = Query(None, alias="from"),
    end: date | None = Query(None, alias="to"),
    currency: Literal["usd", "eur"] = "usd",
    db=Depends(database),
):
    check_dates(start, end)
    card = await find_card(card_id, db)
    saved_days = await get_days(db.commander_recs)
    days = pick_days(saved_days, start, end)

    totals = {}
    popularity = {}
    prices = {}
    if days:
        totals, popularity = await load_popularity(card_id, days, db)
        prices = await load_prices([card_id], days[0], days[-1], currency, db)
    prices = prices.get(card_id, {})

    # cada dia el precio y la popularidad juntos
    history = []
    for day in days:
        row = popularity.get(day)
        commanders = 0
        num_decks = 0
        inclusion = None
        if row is not None:
            commanders = row["commanders"]
            num_decks = row["num_decks"]
            inclusion = round(row["inclusion"], 4)
        history.append({
            "date": day,
            "price": prices.get(day),
            "commanders": commanders,
            "of_commanders": totals.get(day, 0),
            "num_decks": num_decks,
            "inclusion": inclusion,
        })

    pairs = []
    for row in history:
        pairs.append((row["num_decks"], row["price"]))

    first_price = None
    last_price = None
    if prices:
        first_price = prices[min(prices)]
        last_price = prices[max(prices)]
    first_decks = None
    last_decks = None
    if history:
        first_decks = history[0]["num_decks"]
        last_decks = history[-1]["num_decks"]

    missing = []
    if not popularity:
        missing.append("edhrec")
    if not prices:
        missing.append("scryfall")

    return {
        "data": {
            "id": card["_id"],
            "name": card["name"],
            "currency": currency,
            "price": last_price,
            "price_change_percent": get_percent(first_price, last_price),
            "num_decks": last_decks,
            "decks_change_percent": get_percent(first_decks, last_decks),
            "correlation": get_correlation(pairs),
            "history": history,
        },
        "meta": {
            **get_meta(start, end, saved_days, days),
            "sources": await get_sources(db, saved_days),
            "missing": missing,
        },
    }
