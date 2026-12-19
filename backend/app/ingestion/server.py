import asyncio
import hmac
import logging
import os

import grpc
from pymongo.errors import PyMongoError

from app.db import connect, create_indexes, get_db
from app.etl import on_demand, runs
from app.etl.schedule import run_every_day
from app.ingestion import ingestion_pb2 as pb
from app.ingestion import ingestion_pb2_grpc as pb_grpc
from app.logs import request_id, setup_logging

logger = logging.getLogger("deckforge")

PORT = 50051
SOURCES = ["scryfall", "edhrec", "edhrec_on_demand"]
KINDS = ["commanders", "cards"]
# cada cuantos segundos miramos como va en WatchRun
WATCH_EVERY = 1


def to_message(run, pending=0):
    message = pb.Run(
        run_id=run["_id"],
        source=run["source"],
        status=run["status"],
        fetched=run["fetched"],
        stored=run["stored"],
        errors=run["errors"],
        pending=pending,
    )
    message.started_at.FromDatetime(run["started_at"])
    if run["finished_at"] is not None:
        message.finished_at.FromDatetime(run["finished_at"])
    return message


def to_event(run_id, status, result):
    finished = True
    if status == "running":
        finished = False
    return pb.RunEvent(
        run_id=run_id,
        status=status,
        fetched=result["fetched"],
        stored=result["stored"],
        errors=result["errors"],
        finished=finished,
        total=result.get("total", 0),
    )


class Ingestion(pb_grpc.IngestionServicer):
    def __init__(self, db, secret):
        self.db = db
        self.secret = secret

    async def check(self, context):
        # la clave y el id de la peticion vienen en los metadatos
        metadata = dict(context.invocation_metadata())
        request_id.set(metadata.get("x-request-id"))
        secret = metadata.get("x-secret", "")
        if not hmac.compare_digest(secret.encode(), self.secret.encode()):
            await context.abort(grpc.StatusCode.UNAUTHENTICATED, "clave incorrecta")

    async def StartRun(self, request, context):
        await self.check(context)
        if request.source not in SOURCES:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "fuente desconocida")

        if request.request_key:
            run = await self.db.etl_runs.find_one({"request_key": request.request_key})
            if run is not None:
                return to_message(run)

        if request.source == "edhrec_on_demand":
            return await self.ask_edhrec(request, context)

        run_id = await runs.start_run(self.db, request.source, request.request_key)
        if run_id is None:
            await context.abort(grpc.StatusCode.ALREADY_EXISTS, "esta etl ya esta en marcha")
        run = await self.db.etl_runs.find_one({"_id": run_id})
        return to_message(run)

    async def ask_edhrec(self, request, context):
        if request.kind not in KINDS:
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "kind tiene que ser commanders o cards")
        async for card in self.db.cards.find({"_id": {"$in": list(request.card_ids)}}, {"name": 1}):
            on_demand.add(request.kind, card, request.first)
        if on_demand.pending:
            await runs.start_run(self.db, "edhrec_on_demand", request.request_key)

        run = await self.db.etl_runs.find_one({"source": "edhrec_on_demand"}, sort=[("started_at", -1)])
        if run is None:
            return pb.Run(source="edhrec_on_demand")
        return to_message(run, len(on_demand.pending))

    async def GetRun(self, request, context):
        await self.check(context)
        run = await self.db.etl_runs.find_one({"_id": request.run_id})
        if run is None:
            await context.abort(grpc.StatusCode.NOT_FOUND, "esa ejecucion no existe")
        pending = 0
        if run["source"] == "edhrec_on_demand":
            pending = len(on_demand.pending)
        return to_message(run, pending)

    async def WatchRun(self, request, context):
        await self.check(context)
        last = None
        while True:
            # mientras va, lo que lleva esta en memoria. al acabar ya esta en la base de datos
            result = runs.progress.get(request.run_id)
            if result is not None:
                event = to_event(request.run_id, "running", result)
            else:
                run = await self.db.etl_runs.find_one({"_id": request.run_id})
                if run is None:
                    await context.abort(grpc.StatusCode.NOT_FOUND, "esa ejecucion no existe")
                event = to_event(request.run_id, run["status"], run)

            # solo mandamos algo cuando cambia
            if event != last:
                yield event
                last = event
            if event.finished:
                return
            await asyncio.sleep(WATCH_EVERY)


async def main():
    setup_logging()
    secret = os.getenv("INGESTION_SECRET")
    if not secret:
        raise SystemExit("falta INGESTION_SECRET en el .env")
    client = connect()
    if client is None:
        raise SystemExit("falta MONGODB_URI en el .env")

    db = get_db(client)
    try:
        await create_indexes(db)
        await runs.close_old_runs(db)
    except PyMongoError as e:
        # si no hay base de datos arranca igual
        logger.warning("Could not create the indexes: %s", type(e).__name__)
    daily = asyncio.create_task(run_every_day(db))

    server = grpc.aio.server()
    pb_grpc.add_IngestionServicer_to_server(Ingestion(db, secret), server)
    server.add_insecure_port(f"0.0.0.0:{PORT}")
    await server.start()
    logger.info("Servicio de ingesta en el puerto %s", PORT)
    try:
        await server.wait_for_termination()
    finally:
        daily.cancel()
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
