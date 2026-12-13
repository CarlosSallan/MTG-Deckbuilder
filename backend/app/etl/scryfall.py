import asyncio
import gzip
import io
import json
import re
from datetime import datetime, timezone

import pymongo
from pymongo import UpdateOne

from app.etl.client import Source

# en uno viene cada carta una vez, en el otro todos sus prints
CARDS_URL = "https://api.scryfall.com/bulk-data/oracle_cards"
PRINTS_URL = "https://api.scryfall.com/bulk-data/default_cards"
# y aqui lo que sale en cada ilustracion
TAGS_URL = "https://api.scryfall.com/bulk-data/art_tags"
BATCH = 500

source = Source("scryfall", 0.5)


def get_today():
    now = datetime.now(timezone.utc)
    return datetime(now.year, now.month, now.day, tzinfo=timezone.utc)


def get_price(prices, currency):
    # los prints que solo existen en foil no tienen el precio normal
    for name in [currency, f"{currency}_foil", f"{currency}_etched"]:
        if prices.get(name) is not None:
            return float(prices[name])
    return None


def get_cheapest(prints, currency):
    prices = []
    for item in prints:
        if item[currency] is not None:
            prices.append(item[currency])
    if not prices:
        return None
    return min(prices)


def to_stat(value):
    # fuerza o resistencia, en las que ponen * cuenta como 0
    if value is None:
        return None
    number = re.search(r"-?\d+", value)
    if number is None:
        return 0
    return int(number[0])


def clean_card(card, tags):
    # para las de una mas de una cara lo sacamos de card_faces, si no existe se usa la misma 
    faces = card.get("card_faces", [card])
    front = faces[0]

    texts = []
    for face in faces:
        texts.append(face.get("oracle_text", ""))

    art_tags = set()
    for face in [card, *faces]:
        art_tags.update(tags.get(face.get("illustration_id"), []))

    images = card.get("image_uris")
    if images is None:
        images = front.get("image_uris", {})

    colors = card.get("colors")
    if colors is None:
        colors = front.get("colors", [])

    mana_cost = card.get("mana_cost")
    if mana_cost is None:
        mana_cost = front.get("mana_cost", "")

    return {
        # el oracle_id es el mismo en todos los prints, el id es el de cada uno
        "_id": card["oracle_id"],
        "name": card["name"],
        "mana_cost": mana_cost,
        "cmc": card["cmc"],
        "type_line": card["type_line"],
        "oracle_text": "\n//\n".join(texts),
        "keywords": card["keywords"],
        "power": to_stat(front.get("power")),
        "toughness": to_stat(front.get("toughness")),
        "colors": colors,
        "color_identity": card["color_identity"],
        "art_tags": sorted(art_tags),
        "commander_legality": card["legalities"]["commander"],
        "image_small": images.get("small"),
        "image_normal": images.get("normal"),
        "edhrec_rank": card.get("edhrec_rank"),
    }


def read_file(content):
    with gzip.open(io.BytesIO(content), "rt", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                yield json.loads(line)


def is_commander_card(card):
    return card["legalities"]["commander"] in ["legal", "banned"]


def read_cards(content, tags):
    total = 0
    cards = []
    for card in read_file(content):
        total += 1
        if is_commander_card(card):
            cards.append(clean_card(card, tags))
    return total, cards


def get_tag_names(tag_id, tags):
    # con las etiquetas de encima, un elder-dragon tambien es un dragon
    names = set()
    pending = [tag_id]
    while pending:
        tag = tags.get(pending.pop())
        if tag is None or tag["slug"] in names:
            continue
        names.add(tag["slug"])
        for alias in tag["aliases"]:
            names.add(alias.lower().replace(" ", "-"))
        pending.extend(tag["parent_ids"])
    return names


def read_tags(content):
    """Las etiquetas de cada ilustracion."""
    tags = {}
    for tag in read_file(content):
        tags[tag["id"]] = tag

    illustrations = {}
    for tag_id, tag in tags.items():
        names = get_tag_names(tag_id, tags)
        for tagging in tag["taggings"]:
            illustration_id = tagging["illustration_id"]
            if illustration_id not in illustrations:
                illustrations[illustration_id] = set()
            illustrations[illustration_id].update(names)
    return illustrations


def read_prints(content):
    """Los precios de cada print, agrupados por carta."""
    prints = {}
    for card in read_file(content):
        if not is_commander_card(card):
            continue
        usd = get_price(card["prices"], "usd")
        eur = get_price(card["prices"], "eur")
        if usd is None and eur is None:
            continue

        # en las reversibles el oracle_id esta dentro de card_faces
        oracle_id = card.get("oracle_id")
        if oracle_id is None:
            oracle_id = card["card_faces"][0]["oracle_id"]
        if oracle_id not in prints:
            prints[oracle_id] = []
        prints[oracle_id].append({"print_id": card["id"], "usd": usd, "eur": eur})
    return prints


async def save_batch(collection, operations):
    # de 500 en 500 xq la api va lenta
    for i in range(0, len(operations), BATCH):
        with pymongo.timeout(60):
            await collection.bulk_write(operations[i : i + BATCH], ordered=False)


async def save_cards(db, cards, prints):
    today = get_today()
    card_updates = []
    price_updates = []
    for card in cards:
        card_id = card["_id"]
        card_prints = prints.get(card_id, [])
        data = dict(card)
        del data["_id"]
        # el precio de la carta es el del print mas barato
        data["price_usd"] = get_cheapest(card_prints, "usd")
        data["price_eur"] = get_cheapest(card_prints, "eur")
        data["updated_at"] = datetime.now(timezone.utc)
        card_updates.append(UpdateOne({"_id": card_id}, {"$set": data}, upsert=True))

        if card_prints:
            changes = {"$set": {"prints": card_prints}}
            price_updates.append(UpdateOne({"card_id": card_id, "date": today}, changes, upsert=True))

    await save_batch(db.cards, card_updates)
    await save_batch(db.price_snapshots, price_updates)


async def download(url):
    info = await source.get(url)
    file = await source.get(info.json()["jsonl_download_uri"])
    return file.content


async def run(db, result):
    # en otro hilo, que tarda unos segundos y bloquearia la api
    tags = await asyncio.to_thread(read_tags, await download(TAGS_URL))
    total, cards = await asyncio.to_thread(read_cards, await download(CARDS_URL), tags)
    result["fetched"] = total
    prints = await asyncio.to_thread(read_prints, await download(PRINTS_URL))

    await save_cards(db, cards, prints)
    result["stored"] = len(cards)
