import asyncio
import os
import time

import grpc
import pytest
from fastapi import HTTPException
from pymongo import AsyncMongoClient

from app.db import create_indexes
from app.etl import on_demand, runs
from app.ingestion import client
from app.ingestion import ingestion_pb2 as pb
from app.ingestion import ingestion_pb2_grpc as pb_grpc
from app.ingestion import server
from app.ingestion.server import Ingestion
from test_auth import api, db, headers, register

MONGO = os.getenv("TEST_MONGODB_URI", "mongodb://localhost:27017")
SECRET = "clave-de-prueba"


@pytest.fixture(autouse=True)
def fake_etls(monkeypatch):
    # etl de mentira que tardan un poco
    async def fake(db, result):
        await asyncio.sleep(0.3)
        result["fetched"] = 5
        result["stored"] = 5

    async def fake_on_demand(db, result):
        await asyncio.sleep(0.3)
        on_demand.pending.clear()

    etls = {"scryfall": fake, "edhrec": fake, "edhrec_on_demand": fake_on_demand}
    monkeypatch.setattr(runs, "ETLS", etls)
    monkeypatch.setattr(client, "skip_until", 0)
    monkeypatch.setenv("INGESTION_SECRET", SECRET)
    on_demand.pending.clear()


def run_with_service(test):
    async def main():
        mongo = AsyncMongoClient(MONGO, serverSelectionTimeoutMS=2000)
        await mongo.drop_database("deckforge_test")
        db = mongo.deckforge_test
        await create_indexes(db)
        server = grpc.aio.server()
        pb_grpc.add_IngestionServicer_to_server(Ingestion(db, SECRET), server)
        port = server.add_insecure_port("127.0.0.1:0")
        await server.start()
        os.environ["INGESTION_URL"] = f"127.0.0.1:{port}"
        client.open_channel()
        try:
            await test(db)
            # esperamos a las que sigan en marcha
            for task in list(runs.running.values()):
                await task
        finally:
            del os.environ["INGESTION_URL"]
            await client.close_channel()
            await server.stop(0)
            await mongo.drop_database("deckforge_test")
            await mongo.close()

    asyncio.run(main())


def test_same_key_same_run():
    async def test(db):
        request = pb.StartRunRequest(source="scryfall", request_key="clave-1")
        first = await client.call("StartRun", request)
        again = await client.call("StartRun", request)
        assert first.run_id == again.run_id
        assert first.status == "running"
        assert await db.etl_runs.count_documents({}) == 1

        # otra clave con la etl en marcha es un 409
        with pytest.raises(HTTPException) as error:
            await client.start_run("scryfall")
        assert error.value.status_code == 409

        while "scryfall" in runs.running:
            await asyncio.sleep(0.05)
        run = client.to_json(await client.get_run(first.run_id))
        assert run["status"] == "ok"
        assert run["stored"] == 5
        assert run["finished_at"] is not None

    run_with_service(test)


def test_errors_are_http_codes(monkeypatch):
    async def slow_start(db, source, request_key=""):
        await asyncio.sleep(1)

    async def test(db):
        with pytest.raises(HTTPException) as error:
            await client.get_run("no-existe")
        assert error.value.status_code == 404

        with pytest.raises(HTTPException) as error:
            await client.start_run("otra-fuente")
        assert error.value.status_code == 400

        # si tarda mas que el tiempo maximo es un 504
        monkeypatch.setattr(client, "DEADLINE", 0.2)
        monkeypatch.setattr(runs, "start_run", slow_start)
        with pytest.raises(HTTPException) as error:
            await client.start_run("scryfall")
        assert error.value.status_code == 504

        # con otra clave no nos hace caso
        monkeypatch.setenv("INGESTION_SECRET", "otra-clave")
        with pytest.raises(HTTPException) as error:
            await client.get_run("no-existe")
        assert error.value.status_code == 502
        assert await client.get_status() == "down"

    run_with_service(test)


def test_ask_edhrec():
    async def test(db):
        await db.cards.insert_many([{"_id": "a", "name": "Sol Ring"}, {"_id": "b", "name": "Arcane Signet"}])
        assert await client.ask_edhrec("cards", ["a", "b"], False) == 2
        assert await client.get_status() == "ok"

        with pytest.raises(HTTPException) as error:
            await client.call("StartRun", pb.StartRunRequest(source="edhrec_on_demand", kind="otra"))
        assert error.value.status_code == 400

    run_with_service(test)


def test_watch_run(monkeypatch):
    async def step_by_step(db, result):
        result["total"] = 3
        for _ in range(3):
            await asyncio.sleep(0.2)
            result["fetched"] += 1
            result["stored"] += 1

    monkeypatch.setattr(runs, "ETLS", {"edhrec": step_by_step})
    monkeypatch.setattr(server, "WATCH_EVERY", 0.05)

    async def test(db):
        run = await client.start_run("edhrec")
        stream = client.watch_run(run.run_id)
        events = []
        event = await client.next_event(stream)
        while event is not None:
            events.append(event)
            event = await client.next_event(stream)

        # va contando mientras corre y el ultimo dice como acabo
        stored = []
        for event in events:
            stored.append(event["stored"])
        assert stored[0] == 0
        assert 1 in stored
        assert 2 in stored
        assert stored == sorted(stored)
        assert events[-1]["finished"]
        assert events[-1]["status"] == "ok"
        assert events[-1]["stored"] == 3
        assert events[-1]["total"] == 3

        with pytest.raises(HTTPException) as error:
            await client.next_event(client.watch_run("no-existe"))
        assert error.value.status_code == 404

    run_with_service(test)


def test_service_down():
    async def test():
        # un puerto donde no hay nadie
        os.environ["INGESTION_URL"] = "127.0.0.1:1"
        client.open_channel()
        try:
            assert await client.ask_edhrec("cards", ["a"], False) == 0
            # la segunda vez ni lo intenta
            start = time.monotonic()
            assert await client.ask_edhrec("cards", ["a"], False) == 0
            assert time.monotonic() - start < 0.05
            with pytest.raises(HTTPException) as error:
                await client.start_run("scryfall")
            assert error.value.status_code == 503
            assert await client.get_status() == "down"
        finally:
            del os.environ["INGESTION_URL"]
            await client.close_channel()

    asyncio.run(test())


def test_api_without_the_service(api, db):
    register(api, "jefe")
    db.users.update_one({"username": "jefe"}, {"$set": {"role": "admin"}})
    response = api.post("/etl/scryfall/run", headers=headers(api, "jefe"))
    assert response.status_code == 503
    assert api.get("/etl/runs/abc/watch", headers=headers(api, "jefe")).status_code == 503
    assert api.get("/health").json()["ingestion"] == "not configured"
