import re
import unicodedata

import pymongo
from pymongo import UpdateOne

from app.etl.client import Source, SourceError
from app.etl.scryfall import get_today

URL = "https://json.edhrec.com/pages/commanders"
MAX_FAILS = 3

source = Source("edhrec", 1)


async def load_names(db):
    # por nombre, porque el id que trae edhrec es el de un print
    names = {}
    with pymongo.timeout(60):
        async for card in db.cards.find({}, {"name": 1}):
            names[card["name"]] = card["_id"]
            names[card["name"].split(" // ")[0]] = card["_id"]
    return names


def find_card(name, names):
    if name in names:
        return names[name]
    # las parejas de comandantes vienen juntas, nos quedamos con el primero
    return names.get(name.split(" // ")[0])


def get_slug(name):
    # "Atraxa, Praetors' Voice" -> atraxa-praetors-voice
    name = unicodedata.normalize("NFKD", name.split(" // ")[0])
    name = name.encode("ascii", "ignore").decode().lower()
    name = re.sub("[^a-z0-9 -]", "", name)
    return re.sub("[ -]+", "-", name)


def clean_recommendations(page, names):
    # hay cartas en dos listas, nos quedamos con la ultima que es la de su tipo
    cards = {}
    for group in page["container"]["json_dict"]["cardlists"]:
        for view in group["cardviews"]:
            card_id = find_card(view["name"], names)
            if card_id is None or view["potential_decks"] == 0:
                continue
            cards[card_id] = {
                "card_id": card_id,
                "category": group["tag"],
                "synergy": view["synergy"],
                "lift": view.get("lift"),
                "num_decks": view["num_decks"],
                "potential_decks": view["potential_decks"],
                "inclusion": round(view["num_decks"] / view["potential_decks"], 4),
            }
    return list(cards.values())


async def save_ranking(db, views, names):
    today = get_today()
    commanders = {}
    updates = []
    for view in views:
        card_id = find_card(view["name"], names)
        # las parejas de comandantes pueden repetir carta, nos quedamos la primera
        if card_id is None or card_id in commanders:
            continue
        commanders[card_id] = view["slug"]
        data = {
            "name": view["name"],
            "edhrec_slug": view["slug"],
            "rank": view["rank"],
            "num_decks": view["num_decks"],
            "trend_zscore": view.get("trend_zscore"),
        }
        updates.append(UpdateOne({"commander_id": card_id, "date": today}, {"$set": data}, upsert=True))

    if updates:
        with pymongo.timeout(60):
            await db.commanders.bulk_write(updates, ordered=False)
    return commanders


async def add_deck_commanders(db, commanders):
    # los que usa la gente en sus mazos y no estan entre los 100
    for card_id in await db.decks.distinct("commander_id"):
        if card_id not in commanders:
            card = await db.cards.find_one({"_id": card_id})
            commanders[card_id] = get_slug(card["name"])


async def run(db, result):
    names = await load_names(db)
    if not names:
        raise SourceError("edhrec: no hay cartas, lanza antes la etl de scryfall")

    response = await source.get(f"{URL}/year.json")
    views = response.json()["container"]["json_dict"]["cardlists"][0]["cardviews"]
    commanders = await save_ranking(db, views, names)
    await add_deck_commanders(db, commanders)

    # fetched y stored cuentan comandantes
    today = get_today()
    fails = 0
    for commander_id, slug in commanders.items():
        try:
            response = await source.get(f"{URL}/{slug}.json")
        except SourceError as e:
            result["errors"].append(f"{slug}: {e}")
            fails += 1
            if fails == MAX_FAILS:
                # esta caido, no insistimos mas. lo guardado se queda
                raise SourceError("edhrec: demasiados fallos seguidos")
            continue

        fails = 0
        result["fetched"] += 1
        cards = clean_recommendations(response.json(), names)
        await db.commander_recs.update_one(
            {"commander_id": commander_id, "date": today}, {"$set": {"cards": cards}}, upsert=True
        )
        result["stored"] += 1
