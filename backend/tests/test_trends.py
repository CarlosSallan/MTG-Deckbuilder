from datetime import datetime, timedelta, timezone

from test_auth import api, db, headers, register

NOW = datetime.now(timezone.utc)
TODAY = datetime(NOW.year, NOW.month, NOW.day, tzinfo=timezone.utc)


def day(days_ago):
    return TODAY - timedelta(days=days_ago)


def save_card(db, card_id, colors=None, legality="legal"):
    if colors is None:
        colors = ["G"]
    card = {"_id": card_id, "name": card_id, "image_small": "s.jpg", "color_identity": colors}
    card["commander_legality"] = legality
    db.cards.insert_one(card)


def save_price(db, card_id, days_ago, usd):
    prints = [{"print_id": "p", "usd": usd, "eur": None}]
    db.price_snapshots.insert_one({"card_id": card_id, "date": day(days_ago), "prints": prints})


def save_rank(db, card_id, days_ago, rank, num_decks):
    data = {"commander_id": card_id, "date": day(days_ago), "rank": rank, "num_decks": num_decks}
    db.commanders.insert_one(data)


def test_commander_trends(api, db):
    register(api, "ana")
    # el verde sube y se encarece, el azul baja y se abarata
    save_card(db, "verde")
    save_card(db, "azul", ["U"])
    save_card(db, "rojo", ["R"])
    save_rank(db, "verde", 2, 3, 1000)
    save_rank(db, "verde", 0, 1, 1500)
    save_rank(db, "azul", 2, 1, 2000)
    save_rank(db, "azul", 0, 2, 1000)
    save_rank(db, "rojo", 2, 2, 1200)
    save_rank(db, "rojo", 0, 3, 1200)
    save_price(db, "verde", 2, 10.0)
    save_price(db, "verde", 0, 20.0)
    save_price(db, "azul", 2, 4.0)
    save_price(db, "azul", 0, 2.0)
    save_price(db, "rojo", 0, 5.0)
    mine = headers(api, "ana")

    result = api.get("/analytics/commanders/trends?sort=rising", headers=mine).json()
    verde = result["data"]["commanders"][0]
    assert verde["id"] == "verde"
    assert verde["rank_change"] == 2
    assert verde["decks_change_percent"] == 50.0
    assert verde["price_change_percent"] == 100.0
    assert len(verde["history"]) == 2
    # ayer no hubo ranking
    assert result["meta"]["missing_days"] == [day(1).date().isoformat()]
    correlation = result["data"]["correlation"]["decks_change_vs_price_change"]
    assert correlation["n"] == 2
    assert correlation["r"] is None

    result = api.get("/analytics/commanders/trends?colors=GU&limit=1", headers=mine).json()
    assert result["meta"]["total"] == 2
    assert [row["id"] for row in result["data"]["commanders"]] == ["verde"]

    result = api.get(f"/analytics/commanders/trends?to={day(5).date()}", headers=mine).json()
    assert result["data"]["commanders"] == []
    assert result["meta"]["missing"] == ["edhrec", "scryfall"]


def test_card_trend(api, db):
    register(api, "ana")
    save_card(db, "sol-ring")
    for days_ago, decks in [(3, 100), (2, 200), (1, 300)]:
        cards = [{"card_id": "sol-ring", "num_decks": decks, "inclusion": 0.5}]
        db.commander_recs.insert_one({"commander_id": "a", "date": day(days_ago), "cards": cards})
        db.commander_recs.insert_one({"commander_id": "b", "date": day(days_ago), "cards": []})
        save_price(db, "sol-ring", days_ago, decks / 100)

    result = api.get("/analytics/cards/sol-ring/trend", headers=headers(api, "ana")).json()
    assert result["data"]["history"][0] == {
        "date": day(3).date().isoformat(), "price": 1.0, "commanders": 1, "of_commanders": 2,
        "num_decks": 100, "inclusion": 0.5,
    }
    # suben a la vez
    assert result["data"]["correlation"] == {"r": 1.0, "n": 3}
    assert result["data"]["price_change_percent"] == 200.0
    assert api.get("/analytics/cards/nada/trend", headers=headers(api, "ana")).status_code == 404


def test_alerts(api, db):
    register(api, "ana")
    register(api, "luis")
    ana = db.users.find_one({"username": "ana"})
    luis = db.users.find_one({"username": "luis"})
    for card_id in ["comandante", "sube", "centimos", "poco", "de-luis"]:
        save_card(db, card_id)
    save_card(db, "prohibida", legality="banned")
    cards = []
    for card_id in ["sube", "centimos", "poco", "prohibida"]:
        cards.append({"card_id": card_id, "qty": 1})
    db.decks.insert_one({"owner_id": ana["_id"], "name": "mazo", "commander_id": "comandante", "cards": cards})
    db.decks.insert_one({"owner_id": luis["_id"], "name": "otro", "commander_id": "de-luis", "cards": []})
    for card_id, old, new in [("sube", 10, 15), ("centimos", 0.1, 0.5), ("poco", 10, 11), ("de-luis", 5, 10)]:
        save_price(db, card_id, 7, old)
        save_price(db, card_id, 0, new)

    result = api.get("/analytics/alerts", headers=headers(api, "ana")).json()
    alerts = []
    for alert in result["data"]:
        alerts.append((alert["type"], alert["card"]["id"], alert.get("change_percent")))
    assert alerts == [("banned", "prohibida", None), ("price_up", "sube", 50.0)]
    assert result["data"][0]["decks"][0]["name"] == "mazo"

    # con un umbral mas bajo sale tambien la que sube un 10%
    result = api.get("/analytics/alerts?threshold=5", headers=headers(api, "ana")).json()
    assert len(result["data"]) == 3
    assert api.get("/analytics/alerts?days=0", headers=headers(api, "ana")).status_code == 400
