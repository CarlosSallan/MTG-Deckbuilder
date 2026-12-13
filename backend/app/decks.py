from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError

from app.auth import current_user, database
from app.cards import to_json

router = APIRouter(prefix="/decks", tags=["decks"])

MAX_CARDS = 99  # mas el comandante
COMMANDER_TYPES = ["Creature", "Vehicle", "Spacecraft"]


class NewDeck(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    commander_id: str


class DeckName(BaseModel):
    name: str = Field(min_length=1, max_length=60)


class NewCard(BaseModel):
    card_id: str
    qty: int = Field(1, ge=1, le=MAX_CARDS)


class CardQty(BaseModel):
    qty: int = Field(ge=1, le=MAX_CARDS)


def count_cards(deck):
    total = 0
    for item in deck["cards"]:
        total += item["qty"]
    return total


def can_be_commander(card):
    if card["commander_legality"] != "legal":
        return False
    # en las de dos caras solo cuenta la de delante
    front = card["type_line"].split(" // ")[0]
    if "Legendary" in front:
        for card_type in COMMANDER_TYPES:
            if card_type in front:
                return True
    # algunos planeswalkers lo ponen en el texto
    return "can be your commander" in card["oracle_text"]


def can_repeat(card):
    if card["type_line"].startswith("Basic"):
        return True
    return "A deck can have any number of cards named" in card["oracle_text"]


async def find_card(card_id, db):
    card = await db.cards.find_one({"_id": card_id})
    if card is None:
        raise HTTPException(404, "la carta no existe")
    return card


async def find_deck(deck_id, user, db):
    # si el mazo es de otro tambien es un 404
    deck = None
    if ObjectId.is_valid(deck_id):
        deck = await db.decks.find_one({"_id": ObjectId(deck_id), "owner_id": user["_id"]})
    if deck is None:
        raise HTTPException(404, "el mazo no existe")
    return deck


async def deck_to_json(deck, db):
    ids = [deck["commander_id"]]
    for item in deck["cards"]:
        ids.append(item["card_id"])
    cards = {}
    async for card in db.cards.find({"_id": {"$in": ids}}):
        card = to_json(card)
        cards[card["id"]] = card

    commander = cards[deck["commander_id"]]
    price = 0
    if commander["price_usd"] is not None:
        price = commander["price_usd"]
    deck_cards = []
    for item in deck["cards"]:
        card = cards[item["card_id"]]
        card["qty"] = item["qty"]
        if card["price_usd"] is not None:
            price += card["price_usd"] * item["qty"]
        deck_cards.append(card)

    return {
        "id": str(deck["_id"]),
        "name": deck["name"],
        "commander": commander,
        "cards": deck_cards,
        "total_cards": count_cards(deck) + 1,
        "price_usd": round(price, 2),
    }


async def save_cards(deck, cards, db):
    deck["cards"] = cards
    changes = {"cards": cards, "updated_at": datetime.now(timezone.utc)}
    # si otra peticion lo ha cambiado mientras tanto la fecha ya no es la misma
    result = await db.decks.update_one(
        {"_id": deck["_id"], "updated_at": deck["updated_at"]}, {"$set": changes}
    )
    if result.matched_count == 0:
        raise HTTPException(409, "el mazo ha cambiado, vuelve a intentarlo")
    return await deck_to_json(deck, db)


@router.get("")
async def list_decks(user=Depends(current_user), db=Depends(database)):
    decks = []
    async for deck in db.decks.find({"owner_id": user["_id"]}).sort("updated_at", -1):
        commander = await find_card(deck["commander_id"], db)
        decks.append({
            "id": str(deck["_id"]),
            "name": deck["name"],
            "commander": commander["name"],
            "image": commander["image_normal"],
            "color_identity": commander["color_identity"],
            "total_cards": count_cards(deck) + 1,
        })
    return {"decks": decks}


@router.post("", status_code=201)
async def create_deck(data: NewDeck, user=Depends(current_user), db=Depends(database)):
    commander = await find_card(data.commander_id, db)
    if not can_be_commander(commander):
        raise HTTPException(400, "esa carta no puede ser comandante")

    now = datetime.now(timezone.utc)
    deck = {
        "owner_id": user["_id"],
        "name": data.name,
        "commander_id": data.commander_id,
        "cards": [],
        "created_at": now,
        "updated_at": now,
    }
    try:
        await db.decks.insert_one(deck)
    except DuplicateKeyError:
        raise HTTPException(409, "ya tienes un mazo con ese nombre")
    return await deck_to_json(deck, db)


@router.get("/{deck_id}")
async def get_deck(deck_id: str, user=Depends(current_user), db=Depends(database)):
    deck = await find_deck(deck_id, user, db)
    return await deck_to_json(deck, db)


@router.put("/{deck_id}")
async def rename_deck(deck_id: str, data: DeckName, user=Depends(current_user), db=Depends(database)):
    deck = await find_deck(deck_id, user, db)
    changes = {"name": data.name, "updated_at": datetime.now(timezone.utc)}
    try:
        await db.decks.update_one({"_id": deck["_id"]}, {"$set": changes})
    except DuplicateKeyError:
        raise HTTPException(409, "ya tienes un mazo con ese nombre")
    deck["name"] = data.name
    return await deck_to_json(deck, db)


@router.delete("/{deck_id}", status_code=204)
async def delete_deck(deck_id: str, user=Depends(current_user), db=Depends(database)):
    deck = await find_deck(deck_id, user, db)
    await db.decks.delete_one({"_id": deck["_id"]})


@router.post("/{deck_id}/cards")
async def add_card(deck_id: str, data: NewCard, user=Depends(current_user), db=Depends(database)):
    deck = await find_deck(deck_id, user, db)
    card = await find_card(data.card_id, db)
    commander = await find_card(deck["commander_id"], db)

    if card["commander_legality"] != "legal":
        raise HTTPException(400, "esa carta no es legal en commander")
    for color in card["color_identity"]:
        if color not in commander["color_identity"]:
            raise HTTPException(400, "la carta tiene colores que no son del comandante")
    if count_cards(deck) + data.qty > MAX_CARDS:
        raise HTTPException(400, "el mazo no puede pasar de 100 cartas")

    cards = deck["cards"]
    repeated = None
    for item in cards:
        if item["card_id"] == data.card_id:
            repeated = item

    if not can_repeat(card):
        if repeated or data.qty > 1 or data.card_id == deck["commander_id"]:
            raise HTTPException(400, "solo puede haber una copia de esa carta")

    if repeated:
        repeated["qty"] += data.qty
    else:
        cards.append({"card_id": data.card_id, "qty": data.qty})
    return await save_cards(deck, cards, db)


@router.put("/{deck_id}/cards/{card_id}")
async def change_qty(
    deck_id: str, card_id: str, data: CardQty, user=Depends(current_user), db=Depends(database)
):
    deck = await find_deck(deck_id, user, db)
    saved = None
    for item in deck["cards"]:
        if item["card_id"] == card_id:
            saved = item
    if saved is None:
        raise HTTPException(404, "esa carta no esta en el mazo")

    card = await find_card(card_id, db)
    if data.qty > 1 and not can_repeat(card):
        raise HTTPException(400, "solo puede haber una copia de esa carta")
    if count_cards(deck) - saved["qty"] + data.qty > MAX_CARDS:
        raise HTTPException(400, "el mazo no puede pasar de 100 cartas")
    saved["qty"] = data.qty
    return await save_cards(deck, deck["cards"], db)


@router.delete("/{deck_id}/cards/{card_id}")
async def remove_card(deck_id: str, card_id: str, user=Depends(current_user), db=Depends(database)):
    # quita la carta entera, aunque haya varias copias
    deck = await find_deck(deck_id, user, db)
    cards = []
    for item in deck["cards"]:
        if item["card_id"] != card_id:
            cards.append(item)
    if len(cards) == len(deck["cards"]):
        raise HTTPException(404, "esa carta no esta en el mazo")
    return await save_cards(deck, cards, db)
