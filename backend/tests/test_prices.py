from datetime import datetime, timedelta, timezone

import pytest

from test_auth import api, db, headers, register

NOW = datetime.now(timezone.utc)
TODAY = datetime(NOW.year, NOW.month, NOW.day, tzinfo=timezone.utc)


def day(days_ago):
    return (TODAY - timedelta(days=days_ago)).date().isoformat()


def save_price(db, card_id, days_ago, *prices):
    prints = []
    for usd in prices:
        prints.append({"print_id": f"print-{usd}", "usd": usd, "eur": None})
    date = TODAY - timedelta(days=days_ago)
    db.price_snapshots.insert_one({"card_id": card_id, "date": date, "prints": prints})


@pytest.fixture
def deck(api, db):
    # el comandante, una carta y 10 bosques, con precios de hace 3 dias, de hace 2 y de hoy
    register(api, "ana")
    user = db.users.find_one({"username": "ana"})

    for card_id in ["comandante", "carta", "bosque"]:
        db.cards.insert_one({"_id": card_id, "name": card_id})
    cards = [{"card_id": "carta", "qty": 1}, {"card_id": "bosque", "qty": 10}]
    data = {"owner_id": user["_id"], "name": "mazo", "commander_id": "comandante", "cards": cards}
    deck_id = db.decks.insert_one(data).inserted_id

    save_price(db, "comandante", 3, 10.0)
    save_price(db, "carta", 3, 5.0, 2.0, None)
    save_price(db, "bosque", 3, 0.1)
    # hace 2 dias la carta no tenia precio
    save_price(db, "comandante", 2, 12.0)
    save_price(db, "carta", 2, None)
    save_price(db, "bosque", 2, 0.1)
    save_price(db, "comandante", 0, 11.0)
    save_price(db, "carta", 0, 6.0)
    save_price(db, "bosque", 0, 0.2)
    return f"/decks/{deck_id}/price"


def test_price_history(api, deck):
    result = api.get(deck, headers=headers(api, "ana")).json()

    # cuenta el comandante, las copias y el print mas barato
    assert result["data"]["history"] == [
        {"date": day(3), "price": 13.0, "estimated": 0},
        {"date": day(2), "price": 15.0, "estimated": 1},
        {"date": day(0), "price": 19.0, "estimated": 0},
    ]
    assert result["data"]["price"] == 19.0
    assert result["data"]["change"] == 6.0
    assert result["data"]["change_percent"] == 46.15
    assert result["data"]["cards"][0] == {
        "id": "comandante", "name": "comandante", "qty": 1, "price": 11.0, "change": 1.0,
    }
    # ayer no se hizo la carga
    assert result["meta"]["missing_days"] == [day(1)]
    assert result["meta"]["available_from"] == day(3)


def test_price_between_two_dates(api, deck):
    mine = headers(api, "ana")
    result = api.get(f"{deck}?from={day(30)}&to={day(2)}&limit=1", headers=mine).json()
    assert [row["date"] for row in result["data"]["history"]] == [day(3), day(2)]
    assert len(result["data"]["cards"]) == 1
    assert result["meta"]["missing_days"] == []

    assert api.get(f"{deck}?from={day(0)}&to={day(2)}", headers=mine).status_code == 400
    assert api.get(f"{deck}?from=ayer", headers=mine).status_code == 400


def test_price_without_data(api, deck):
    mine = headers(api, "ana")
    # no hay precios en euros, ni de hace un mes
    for query in ["currency=eur", f"to={day(30)}"]:
        response = api.get(f"{deck}?{query}", headers=mine)
        assert response.status_code == 200
        assert response.json()["data"]["price"] is None
        assert response.json()["data"]["history"] == []
        assert response.json()["meta"]["missing"] == ["scryfall"]
        assert response.json()["meta"]["without_price"] == ["bosque", "carta", "comandante"]


def test_price_of_other_users_deck(api, deck):
    register(api, "luis")
    assert api.get(deck).status_code == 401
    assert api.get(deck, headers=headers(api, "luis")).status_code == 404
