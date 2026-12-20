import asyncio
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Query

from app import cache
from app.auth import current_user, database
from app.cards import to_json
from app.decks import find_card, find_deck
from app.ingestion import client as ingestion
from app.search import only_colors

router = APIRouter(tags=["analytics"], dependencies=[Depends(current_user)])

MAX_AGE = timedelta(days=2)
# las de cada carta las pedimos cada 7 dias
MAX_CARD_AGE = timedelta(days=7)
MIN_LIFT = 1.5
# en la curva, de 7 para arriba van juntas
LAST_CMC = 7
CATEGORIES = {
    "creatures": "Creature",
    "planeswalkers": "Planeswalker",
    "battles": "Battle",
    "instants": "Instant",
    "sorceries": "Sorcery",
    "artifacts": "Artifact",
    "enchantments": "Enchantment",
    "lands": "Land",
}
Category = Literal[
    "creatures", "planeswalkers", "battles", "instants", "sorceries", "artifacts", "enchantments", "lands"
]


def get_score(inclusion, synergy, fit):
    # la sinergia negativa no resta
    if synergy < 0:
        synergy = 0
    commander_score = 0.6 * inclusion + 0.4 * synergy
    return round(0.25 * commander_score + 0.75 * fit, 4)


def is_old(date, max_age):
    if date is None:
        return True
    age = datetime.now(timezone.utc) - date
    return age > max_age


def to_source(name, date):
    return {"source": name, "updated_at": date, "stale": is_old(date, MAX_AGE)}


async def get_prices_date(db):
    # lo revisamos 1 ve< al dia
    date = cache.get("prices_date")
    if date is not None:
        return date
    last = await db.price_snapshots.find_one({}, {"date": 1}, sort=[("date", -1)])
    if last is None:
        return None
    cache.put("prices_date", last["date"])
    return last["date"]


async def ask_edhrec(db, kind, cards, first=False):
    # pide lo que falta en segundo plano y devuelve cuantas quedan
    if not cards:
        return 0
    ids = []
    for card in cards:
        ids.append(card["_id"])
    return await ingestion.ask_edhrec(kind, ids, first)


async def get_commander(commander_id, db):
    # el comandante, lo que dice edhrec de el y las cartas que se le pueden recomendar
    # solo cambia con la carga diaria, asi que lo guardamos un rato
    key = "commander:" + commander_id
    data = cache.get(key)
    if data is not None:
        return data

    commander = await find_card(commander_id, db)
    saved = await db.commander_recs.find_one({"commander_id": commander_id}, sort=[("date", -1)])
    data = {"commander": commander, "saved": saved, "cards": []}
    if saved is None:
        # sin datos de edhrec no lo guardamos, asi se ven en cuanto lleguen
        return data

    ids = []
    for item in saved["cards"]:
        ids.append(item["card_id"])
    # las tierras basicas no las recomendamos
    filters = {"_id": {"$in": ids}, "commander_legality": "legal", "type_line": {"$not": {"$regex": "^Basic"}}}
    filters.update(only_colors("color_identity", commander["color_identity"]))
    async for card in db.cards.find(filters, {"art_tags": 0}):
        data["cards"].append(card)
    cache.put(key, data)
    return data


def is_wanted(card, category, max_price, currency):
    # los filtros de la peticion, sobre las cartas guardadas
    if category:
        # en las de dos caras solo miramos la de delante
        front = card["type_line"].split("/")[0]
        if CATEGORIES[category] not in front:
            return False
    if max_price is not None:
        price = card.get(f"price_{currency}")
        if price is None or price > max_price:
            return False
    return True


async def get_matches(deck, db):
    # con cuantas cartas del mazo va cada una
    ids = []
    for item in deck["cards"]:
        ids.append(item["card_id"])
    filters = {"_id": {"$in": ids}, "type_line": {"$not": {"$regex": "^[^/]*Land"}}}
    rows, cards = await asyncio.gather(
        db.card_recs.find({"_id": {"$in": ids}}).to_list(),
        db.cards.find(filters, {"name": 1}).to_list(),
    )

    dates = {}
    matches = {}
    for row in rows:
        dates[row["_id"]] = row["date"]
        for item in row["cards"]:
            if item["lift"] >= MIN_LIFT:
                matches[item["card_id"]] = matches.get(item["card_id"], 0) + 1

    old = []
    for card in cards:
        if is_old(dates.get(card["_id"]), MAX_CARD_AGE):
            old.append(card)
    waiting = await ask_edhrec(db, "cards", old)
    return matches, waiting


@router.get("/decks/{deck_id}/recommendations")
async def get_deck_recommendations(
    deck_id: str,
    category: Category | None = None,
    max_price: float | None = Query(None, ge=0),
    currency: Literal["usd", "eur"] = "usd",
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    user=Depends(current_user),
    db=Depends(database),
):
    deck = await find_deck(deck_id, user, db)
    data = await get_commander(deck["commander_id"], db)
    commander = data["commander"]
    saved = data["saved"]

    missing = []
    stats = {}
    edhrec_date = None
    pending = 0
    if saved is None:
        missing.append("edhrec")
        pending = await ask_edhrec(db, "commanders", [commander], first=True)
    else:
        edhrec_date = saved["date"]
        for item in saved["cards"]:
            stats[item["card_id"]] = item

    matches, waiting = await get_matches(deck, db)
    pending += waiting

    # quitamos las que ya estan en el mazo
    stats.pop(commander["_id"], None)
    for item in deck["cards"]:
        stats.pop(item["card_id"], None)

    # la que va con mas cartas del mazo tiene un 1
    most_matches = 1
    for card_id in stats:
        most_matches = max(most_matches, matches.get(card_id, 0))

    cards = []
    for card in data["cards"]:
        if card["_id"] not in stats:
            continue
        if not is_wanted(card, category, max_price, currency):
            continue
        card = to_json(dict(card))
        item = stats[card["id"]]
        card["inclusion"] = item["inclusion"]
        card["synergy"] = item["synergy"]
        card["num_decks"] = item["num_decks"]
        card["matches"] = matches.get(card["id"], 0)
        fit = card["matches"] / most_matches
        card["score"] = get_score(item["inclusion"], item["synergy"], fit)
        cards.append(card)
    cards.sort(key=lambda card: (-card["score"], card["name"]))

    start = (page - 1) * limit
    sources = [to_source("edhrec", edhrec_date), to_source("scryfall", await get_prices_date(db))]
    return {
        "data": cards[start : start + limit],
        "meta": {
            "page": page,
            "limit": limit,
            "total": len(cards),
            "sources": sources,
            "missing": missing,
            "pending": pending,
        },
    }


def get_type(card):
    # en las de dos caras solo miramos la de delante
    front = card["type_line"].split(" // ")[0]
    if "Land" in front:
        return "lands"
    # una criatura artefacto cuenta como criatura
    for name, type_name in CATEGORIES.items():
        if type_name in front:
            return name
    return "other"


async def count_deck(deck, db):
    # cuantas cartas del mazo hay de cada tipo y de cada coste
    quantities = {}
    for item in deck["cards"]:
        quantities[item["card_id"]] = item["qty"]

    types = {}
    curve = {}
    async for card in db.cards.find({"_id": {"$in": list(quantities)}}):
        qty = quantities[card["_id"]]
        name = get_type(card)
        types[name] = types.get(name, 0) + qty
        if name != "lands":
            cmc = int(card["cmc"])
            curve[cmc] = curve.get(cmc, 0) + qty
    return {"types": types, "curve": curve}


def get_columns(curve):
    columns = {}
    for cmc in range(LAST_CMC + 1):
        columns[str(cmc)] = 0
    for cmc, qty in curve.items():
        column = str(min(int(cmc), LAST_CMC))
        columns[column] += qty
    return columns


def get_average_cmc(curve):
    total = 0
    cards = 0
    for cmc, qty in curve.items():
        total += int(cmc) * qty
        cards += qty
    if cards == 0:
        return None
    return round(total / cards, 2)


def compare(deck, average):
    difference = None
    if deck is not None and average is not None:
        difference = round(deck - average, 2)
    return {"deck": deck, "average": average, "difference": difference}


@router.get("/decks/{deck_id}/analysis")
async def get_deck_analysis(deck_id: str, user=Depends(current_user), db=Depends(database)):
    deck = await find_deck(deck_id, user, db)
    data = await get_commander(deck["commander_id"], db)
    commander = data["commander"]
    saved = data["saved"]

    average = None
    edhrec_date = None
    pending = 0
    if saved is None or "average" not in saved:
        # los que guardamos antes no tienen el mazo medio
        pending = await ask_edhrec(db, "commanders", [commander], first=True)
    else:
        average = saved["average"]
        edhrec_date = saved["date"]

    missing = []
    average_types = {}
    average_columns = {}
    average_cmc = None
    if average is None:
        missing.append("edhrec")
    else:
        average_types = average["types"]
        average_columns = get_columns(average["curve"])
        average_cmc = get_average_cmc(average["curve"])

    counts = await count_deck(deck, db)
    types = []
    for name in CATEGORIES:
        row = compare(counts["types"].get(name, 0), average_types.get(name))
        types.append({"type": name, **row})
    curve = []
    for cmc, qty in get_columns(counts["curve"]).items():
        row = compare(qty, average_columns.get(cmc))
        curve.append({"cmc": int(cmc), **row})

    sources = [to_source("edhrec", edhrec_date), to_source("scryfall", await get_prices_date(db))]
    return {
        "data": {
            "average_cmc": compare(get_average_cmc(counts["curve"]), average_cmc),
            "types": types,
            "curve": curve,
        },
        "meta": {"sources": sources, "missing": missing, "pending": pending},
    }


@router.get("/cards/{card_id}/recommendations")
async def get_card_recommendations(
    card_id: str,
    colors: str = Query("", pattern="^[WUBRGC]*$", max_length=6),
    limit: int = Query(10, ge=1, le=50),
    db=Depends(database),
):
    card = await find_card(card_id, db)
    saved = await db.card_recs.find_one({"_id": card_id})

    missing = []
    stats = {}
    edhrec_date = None
    if saved is None:
        missing.append("edhrec")
    else:
        edhrec_date = saved["date"]
        for item in saved["cards"]:
            stats[item["card_id"]] = item

    pending = 0
    if is_old(edhrec_date, MAX_CARD_AGE):
        # la ponemos la primera de la cola
        pending = await ask_edhrec(db, "cards", [card], first=True)

    filters = {
        "_id": {"$in": list(stats)},
        "commander_legality": "legal",
        "type_line": {"$not": {"$regex": "^Basic"}},
    }
    if colors:
        filters.update(only_colors("color_identity", list(colors)))

    cards = []
    async for related in db.cards.find(filters):
        related = to_json(related)
        item = stats[related["id"]]
        related["inclusion"] = item["inclusion"]
        related["lift"] = item["lift"]
        related["num_decks"] = item["num_decks"]
        related["score"] = item["score"]
        cards.append(related)
    cards.sort(key=lambda card: (-card["score"], card["name"]))

    sources = [
        {"source": "edhrec", "updated_at": edhrec_date, "stale": is_old(edhrec_date, MAX_CARD_AGE)},
        to_source("scryfall", await get_prices_date(db)),
    ]
    return {
        "data": cards[:limit],
        "meta": {"limit": limit, "total": len(cards), "sources": sources, "missing": missing, "pending": pending},
    }
