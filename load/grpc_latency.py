# cuanto tarda leer una ejecucion de la etl directamente de atlas y por grpc
# va dentro del contenedor de la api, que llega a atlas y al servicio de ingesta:
# docker compose exec -T api python - < load/grpc_latency.py
import asyncio
import statistics
import time

from fastapi import HTTPException

from app.db import connect, get_db
from app.ingestion import client
from app.ingestion import ingestion_pb2 as pb

TIMES = 200


async def measure(call):
    # la primera abre las conexiones, no la contamos
    await call()
    times = []
    for _ in range(TIMES):
        start = time.perf_counter()
        await call()
        times.append((time.perf_counter() - start) * 1000)
    times.sort()
    return {
        "median": statistics.median(times),
        "p95": times[int(TIMES * 0.95)],
        "mean": statistics.mean(times),
    }


async def main():
    mongo = connect()
    db = get_db(mongo)
    client.open_channel()
    last = await db.etl_runs.find_one({"status": "ok"}, sort=[("started_at", -1)])
    run_id = last["_id"]

    async def direct():
        await db.etl_runs.find_one({"_id": run_id})

    async def with_grpc():
        await client.get_run(run_id)

    async def only_grpc():
        # el servicio la rechaza antes de ir a la base de datos
        try:
            await client.call("StartRun", pb.StartRunRequest(source="ninguna"))
        except HTTPException:
            pass

    rows = [
        ("Directly from Atlas", await measure(direct)),
        ("Through gRPC (GetRun)", await measure(with_grpc)),
        ("gRPC only, no database", await measure(only_grpc)),
    ]
    print(f"{TIMES} calls each, in ms")
    print("| Call | Median | p95 | Mean |")
    print("|---|---|---|---|")
    for name, result in rows:
        print(f"| {name} | {result['median']:.1f} | {result['p95']:.1f} | {result['mean']:.1f} |")

    await client.close_channel()
    await mongo.close()


asyncio.run(main())
