# necesitan un mongo de pruebas:  docker run -d --rm -p 27017:27017 mongo:8.0
# desde backend:  pytest
import asyncio
import gzip
import json
import os

import httpx
import pytest
from pymongo import AsyncMongoClient

from app.db import create_indexes
from app.etl import runs, scryfall
from app.etl.client import Source, SourceError

MONGO = os.getenv("TEST_MONGODB_URI", "mongodb://localhost:27017")


def make_card(number, **changes):
    card = {
        "id": f"id-{number}",
        "oracle_id": f"oracle-{number}",
        "name": f"Carta {number}",
        "mana_cost": "{1}{G}",
        "cmc": 2.0,
        "type_line": "Creature",
        "oracle_text": "Trample",
        "keywords": ["Trample"],
        "colors": ["G"],
        "color_identity": ["G"],
        "illustration_id": f"art-{number}",
        "legalities": {"commander": "legal"},
        "image_uris": {"small": "s.jpg", "normal": "n.jpg"},
        "prices": {"usd": "1.50", "eur": None},
    }
    card.update(changes)
    return card


TAGS = [
    {"id": "1", "slug": "dragon", "aliases": ["Hellkite"], "parent_ids": [], "taggings": []},
    {"id": "2", "slug": "elder-dragon", "aliases": [], "parent_ids": ["1"], "taggings": [{"illustration_id": "art-1"}]},
]


def fake_scryfall(cards, prints):
    files = {"oracle_cards": cards, "default_cards": prints, "art_tags": TAGS}

    def answer(request):
        name = request.url.path.split("/")[-1]
        if request.url.host == "api.scryfall.com":
            return httpx.Response(200, json={"jsonl_download_uri": f"https://data.scryfall.io/{name}"})
        lines = "\n".join(json.dumps(card) for card in files[name])
        return httpx.Response(200, content=gzip.compress(lines.encode()))

    return httpx.MockTransport(answer)


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    real_sleep = asyncio.sleep

    async def fast_sleep(seconds):
        await real_sleep(0)

    monkeypatch.setattr("app.etl.client.asyncio.sleep", fast_sleep)


def run_with_db(test):
    async def main():
        client = AsyncMongoClient(MONGO, serverSelectionTimeoutMS=2000)
        await client.drop_database("deckforge_test")
        await create_indexes(client.deckforge_test)
        await test(client.deckforge_test)
        await client.drop_database("deckforge_test")
        await client.close()

    asyncio.run(main())


async def launch(db):
    run_id = await runs.start_run(db, "scryfall")
    await runs.running["scryfall"]
    return await db.etl_runs.find_one({"_id": run_id})


def test_two_faced_card():
    face = {"name": "A", "oracle_text": "uno", "colors": ["U"], "mana_cost": "{U}", "image_uris": {"normal": "a.jpg"}}
    card = make_card(1, card_faces=[face, {"name": "B", "oracle_text": "dos"}])
    for field in ["image_uris", "oracle_text", "colors", "mana_cost"]:
        del card[field]

    clean = scryfall.clean_card(card, {})
    assert clean["image_normal"] == "a.jpg"
    assert clean["oracle_text"] == "uno\n//\ndos"
    assert clean["colors"] == ["U"]


def test_etl_twice_does_not_duplicate(monkeypatch):
    token = make_card(3, legalities={"commander": "not_legal"})
    cards = [make_card(1), make_card(2), token]

    async def test(db):
        monkeypatch.setattr(scryfall.source, "transport", fake_scryfall(cards, cards))
        first = await launch(db)
        assert first["status"] == "ok"
        assert first["fetched"] == 3
        assert first["stored"] == 2

        # la segunda vez la carta 1 viene con otro print y otro precio
        changed = make_card(1, id="id-nuevo", prices={"usd": "9.00", "eur": None})
        monkeypatch.setattr(scryfall.source, "transport", fake_scryfall([changed, make_card(2), token], [changed]))
        await launch(db)

        assert await db.cards.count_documents({}) == 2
        assert await db.price_snapshots.count_documents({}) == 2
        card = await db.cards.find_one({"_id": "oracle-1"})
        assert card["price_usd"] == 9.0
        # con la etiqueta de encima y su sinonimo
        assert card["art_tags"] == ["dragon", "elder-dragon", "hellkite"]

    run_with_db(test)


def test_price_of_every_print(monkeypatch):
    foil = {"usd": None, "usd_foil": "0.80", "eur": None}
    prints = [
        make_card(1, id="print-a", prices={"usd": "5.00", "eur": "4.00"}),
        make_card(1, id="print-b", prices=foil),
        make_card(1, id="print-sin-precio", prices={"usd": None, "eur": None}),
    ]
    # en las reversibles el oracle_id no esta arriba
    reversible = make_card(1, id="print-c", card_faces=[{"oracle_id": "oracle-1"}])
    del reversible["oracle_id"]
    prints.append(reversible)

    async def test(db):
        monkeypatch.setattr(scryfall.source, "transport", fake_scryfall([make_card(1)], prints))
        await launch(db)

        snapshot = await db.price_snapshots.find_one({"card_id": "oracle-1"})
        assert snapshot["prints"] == [
            {"print_id": "print-a", "usd": 5.0, "eur": 4.0},
            {"print_id": "print-b", "usd": 0.8, "eur": None},
            {"print_id": "print-c", "usd": 1.5, "eur": None},
        ]
        # la carta se queda con el mas barato
        card = await db.cards.find_one({"_id": "oracle-1"})
        assert card["price_usd"] == 0.8
        assert card["price_eur"] == 4.0

    run_with_db(test)


def test_source_down_keeps_the_data(monkeypatch):
    async def test(db):
        monkeypatch.setattr(scryfall.source, "transport", fake_scryfall([make_card(1)], [make_card(1)]))
        await launch(db)

        monkeypatch.setattr(scryfall.source, "transport", httpx.MockTransport(lambda request: httpx.Response(503)))
        run = await launch(db)
        assert run["status"] == "failed"
        assert "HTTP 503" in run["errors"][0]
        assert await db.cards.count_documents({}) == 1

    run_with_db(test)


# codigos que devuelve la api, peticiones que tenemos que hacer
@pytest.mark.parametrize("codes, calls", [([500, 429, 200], 3), ([404], 1), ([503, 503, 503, 503], 4)])
def test_retries(codes, calls):
    requests = []

    def answer(request):
        requests.append(request)
        return httpx.Response(codes[len(requests) - 1])

    source = Source("prueba", 0)
    source.transport = httpx.MockTransport(answer)

    if codes[-1] == 200:
        assert asyncio.run(source.get("https://prueba.com")).status_code == 200
    else:
        with pytest.raises(SourceError):
            asyncio.run(source.get("https://prueba.com"))
    assert len(requests) == calls


def test_timeout_is_retried():
    requests = []

    def answer(request):
        requests.append(request)
        raise httpx.ReadTimeout("tarda mucho")

    source = Source("prueba", 0)
    source.transport = httpx.MockTransport(answer)
    with pytest.raises(SourceError):
        asyncio.run(source.get("https://prueba.com"))
    assert len(requests) == 4
