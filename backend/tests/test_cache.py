from test_analytics import TODAY, save_card, save_deck, stat
from test_auth import api, db, headers, register

from app import cache


def test_cache_keeps_it_for_a_while(monkeypatch):
    cache.clear()
    cache.put("a", 1)
    assert cache.get("a") == 1
    assert cache.get("b") is None

    # pasado el tiempo ya no esta
    monkeypatch.setattr(cache, "TTL", -1)
    cache.put("a", 1)
    assert cache.get("a") is None


def test_cache_drops_the_oldest(monkeypatch):
    cache.clear()
    monkeypatch.setattr(cache, "MAX_ITEMS", 2)
    cache.put("a", 1)
    cache.put("b", 2)
    cache.put("c", 3)
    assert cache.get("a") is None
    assert cache.get("b") == 2
    assert cache.get("c") == 3


def test_recommendations_come_from_memory(api, db):
    register(api, "ana")
    save_card(db, "jefa", "Legendary Creature — Elf")
    save_card(db, "elfo", "Creature — Elf")
    deck_id = save_deck(db, "ana", [])
    db.commander_recs.insert_one({"commander_id": "jefa", "date": TODAY, "cards": [stat("elfo", 0.5, 0.2)]})
    mine = headers(api, "ana")
    url = f"/decks/{deck_id}/recommendations"
    assert len(api.get(url, headers=mine).json()["data"]) == 1

    # aunque se borre de atlas, durante un rato sale de memoria
    db.commander_recs.delete_many({})
    assert len(api.get(url, headers=mine).json()["data"]) == 1

    cache.clear()
    assert api.get(url, headers=mine).json()["meta"]["missing"] == ["edhrec"]
