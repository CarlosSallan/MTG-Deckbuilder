from datetime import datetime, timezone

from test_auth import api, db, headers, register

TODAY = datetime.now(timezone.utc)


def save_card(db, card_id, type_line, cmc=2, colors=None, price=1, legality="legal"):
    if colors is None:
        colors = ["G"]
    card = {"_id": card_id, "name": card_id, "type_line": type_line, "cmc": cmc, "color_identity": colors}
    card["commander_legality"] = legality
    card["price_usd"] = price
    card["price_eur"] = price
    db.cards.insert_one(card)


def save_deck(db, username, cards):
    user = db.users.find_one({"username": username})
    items = []
    for card_id, qty in cards:
        items.append({"card_id": card_id, "qty": qty})
    deck = {"owner_id": user["_id"], "name": "mazo", "commander_id": "jefa", "cards": items}
    return str(db.decks.insert_one(deck).inserted_id)


def stat(card_id, inclusion, synergy):
    return {"card_id": card_id, "inclusion": inclusion, "synergy": synergy, "num_decks": 100, "lift": 1}


def test_deck_recommendations(api, db):
    register(api, "ana")
    save_card(db, "jefa", "Legendary Creature — Elf")
    save_card(db, "elfo", "Creature — Elf")
    save_card(db, "ritual", "Sorcery", price=20)
    save_card(db, "anillo", "Artifact")
    save_card(db, "azul", "Instant", colors=["U"])
    save_card(db, "prohibida", "Creature — Elf", legality="banned")
    save_card(db, "Forest", "Basic Land — Forest")
    deck_id = save_deck(db, "ana", [("anillo", 1)])
    mine = headers(api, "ana")

    response = api.get(f"/decks/{deck_id}/recommendations", headers=mine).json()
    assert response["data"] == []
    assert response["meta"]["missing"] == ["edhrec"]

    cards = [stat("elfo", 0.5, 0.2), stat("ritual", 0.9, -0.3), stat("anillo", 0.8, 0)]
    for card_id in ["azul", "prohibida", "Forest", "jefa"]:
        cards.append(stat(card_id, 0.9, 0.9))
    db.commander_recs.insert_one({"commander_id": "jefa", "date": TODAY, "cards": cards})
    # el elfo va bien con el anillo
    elfo = {"card_id": "elfo", "inclusion": 0.3, "synergy": 0, "num_decks": 10, "lift": 2, "score": 1}
    db.card_recs.insert_one({"_id": "anillo", "date": TODAY, "cards": [elfo]})

    response = api.get(f"/decks/{deck_id}/recommendations", headers=mine).json()
    # fuera las de otro color, las prohibidas, las basicas, el comandante y las del mazo
    names = []
    for card in response["data"]:
        names.append(card["name"])
    assert names == ["elfo", "ritual"]
    assert response["meta"]["missing"] == []
    elfo = response["data"][0]
    assert elfo["matches"] == 1
    # 25 % comandante (60 % inclusion + 40 % sinergia) y 75 % encaje con el mazo
    assert elfo["score"] == round(0.25 * (0.6 * 0.5 + 0.4 * 0.2) + 0.75 * 1, 4)
    # la sinergia negativa no resta
    assert response["data"][1]["score"] == round(0.25 * 0.6 * 0.9, 4)

    response = api.get(f"/decks/{deck_id}/recommendations?category=sorceries", headers=mine).json()
    assert len(response["data"]) == 1
    assert response["data"][0]["name"] == "ritual"
    response = api.get(f"/decks/{deck_id}/recommendations?max_price=5", headers=mine).json()
    assert response["meta"]["total"] == 1

    # el mazo de otro no se ve
    register(api, "luis")
    response = api.get(f"/decks/{deck_id}/recommendations", headers=headers(api, "luis"))
    assert response.status_code == 404


def test_deck_analysis(api, db):
    register(api, "ana")
    save_card(db, "jefa", "Legendary Creature — Elf", cmc=3)
    save_card(db, "elfo", "Creature — Elf", cmc=1)
    save_card(db, "dragon", "Creature — Dragon", cmc=8)
    save_card(db, "ritual", "Sorcery", cmc=2)
    save_card(db, "Forest", "Basic Land — Forest", cmc=0)
    deck_id = save_deck(db, "ana", [("elfo", 2), ("dragon", 1), ("ritual", 1), ("Forest", 10)])
    mine = headers(api, "ana")

    response = api.get(f"/decks/{deck_id}/analysis", headers=mine).json()
    assert response["meta"]["missing"] == ["edhrec"]
    types = {}
    for row in response["data"]["types"]:
        types[row["type"]] = row
    assert types["creatures"]["deck"] == 3
    assert types["lands"]["deck"] == 10
    assert types["creatures"]["average"] is None

    average = {"types": {"creatures": 30, "lands": 37}, "curve": {"1": 10, "2": 10, "9": 5}}
    db.commander_recs.insert_one({"commander_id": "jefa", "date": TODAY, "cards": [], "average": average})
    response = api.get(f"/decks/{deck_id}/analysis", headers=mine).json()
    assert response["meta"]["missing"] == []
    data = response["data"]
    types = {}
    for row in data["types"]:
        types[row["type"]] = row
    assert types["creatures"] == {"type": "creatures", "deck": 3, "average": 30, "difference": -27}

    curve = {}
    for row in data["curve"]:
        curve[row["cmc"]] = row
    assert len(curve) == 8
    assert curve[1]["deck"] == 2
    assert curve[7] == {"cmc": 7, "deck": 1, "average": 5, "difference": -4}
    assert curve[0]["deck"] == 0
    # (1 * 2 + 8 + 2) / 4 cartas
    assert data["average_cmc"]["deck"] == 3
    assert data["average_cmc"]["average"] == round((10 + 20 + 45) / 25, 2)
