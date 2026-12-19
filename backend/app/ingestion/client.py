import logging
import os
import time
import uuid
from datetime import timezone

import grpc
from fastapi import HTTPException

from app.ingestion import ingestion_pb2 as pb
from app.ingestion import ingestion_pb2_grpc as pb_grpc
from app.logs import request_id

logger = logging.getLogger("deckforge")

DEADLINE = 5
ASK_DEADLINE = 1
WAIT_AFTER_FAIL = 30
# una etl tarda unos minutos, si pasa de aqui la web vuelve a preguntar
WATCH_DEADLINE = 600
HTTP_CODES = {
    grpc.StatusCode.INVALID_ARGUMENT: 400,
    grpc.StatusCode.NOT_FOUND: 404,
    grpc.StatusCode.ALREADY_EXISTS: 409,
    grpc.StatusCode.UNAVAILABLE: 503,
    grpc.StatusCode.DEADLINE_EXCEEDED: 504,
}

channel = None
stub = None
# tiempo q si ha fallado esperar, para no reintentar
skip_until = 0


def open_channel():
    global channel, stub
    url = os.getenv("INGESTION_URL")
    if url:
        channel = grpc.aio.insecure_channel(url)
        stub = pb_grpc.IngestionStub(channel)


async def close_channel():
    global channel, stub
    if channel is not None:
        await channel.close()
    channel = None
    stub = None


def get_metadata():
    # la clave para que nos haga caso y el id para seguir la peticion en los logs
    metadata = [("x-secret", os.getenv("INGESTION_SECRET", ""))]
    if request_id.get():
        metadata.append(("x-request-id", request_id.get()))
    return metadata


def to_http_error(error):
    code = HTTP_CODES.get(error.code(), 502)
    return HTTPException(code, f"servicio de ingesta: {error.details()}")


async def call(name, request, deadline=None):
    if stub is None:
        raise HTTPException(503, "servicio de ingesta no configurado")
    if deadline is None:
        deadline = DEADLINE
    method = getattr(stub, name)
    try:
        return await method(request, timeout=deadline, metadata=get_metadata())
    except grpc.aio.AioRpcError as e:
        raise to_http_error(e)


def to_json(run):
    finished_at = None
    if run.HasField("finished_at"):
        finished_at = run.finished_at.ToDatetime(tzinfo=timezone.utc)
    return {
        "id": run.run_id,
        "source": run.source,
        "status": run.status,
        "fetched": run.fetched,
        "stored": run.stored,
        "errors": list(run.errors),
        "started_at": run.started_at.ToDatetime(tzinfo=timezone.utc),
        "finished_at": finished_at,
        "pending": run.pending,
    }


async def start_run(source):
    # una clave nueva por cada vez que el admin le da al boton
    request = pb.StartRunRequest(source=source, request_key=uuid.uuid4().hex)
    return await call("StartRun", request)


async def get_run(run_id):
    return await call("GetRun", pb.GetRunRequest(run_id=run_id))


def watch_run(run_id):
    # devuelve el stream, los eventos se leen con next_event
    if stub is None:
        raise HTTPException(503, "servicio de ingesta no configurado")
    request = pb.GetRunRequest(run_id=run_id)
    return stub.WatchRun(request, timeout=WATCH_DEADLINE, metadata=get_metadata())


async def next_event(stream):
    # None cuando ya no hay mas
    try:
        event = await stream.read()
    except grpc.aio.AioRpcError as e:
        raise to_http_error(e)
    if event == grpc.aio.EOF:
        return None
    return {
        "id": event.run_id,
        "status": event.status,
        "fetched": event.fetched,
        "stored": event.stored,
        "total": event.total,
        "errors": list(event.errors),
        "finished": event.finished,
    }


async def ask_edhrec(kind, card_ids, first):
    # si el servicio no contesta seguimos con lo que hay guardado
    global skip_until
    if time.monotonic() < skip_until:
        return 0
    request = pb.StartRunRequest(source="edhrec_on_demand", kind=kind, card_ids=card_ids, first=first)
    try:
        run = await call("StartRun", request, deadline=ASK_DEADLINE)
    except HTTPException as e:
        logger.warning("No se ha podido pedir a edhrec: %s", e.detail)
        skip_until = time.monotonic() + WAIT_AFTER_FAIL
        return 0
    return run.pending


async def get_status():
    if stub is None:
        return "not configured"
    # si contesta que no existe es que esta vivo
    try:
        await call("GetRun", pb.GetRunRequest(run_id=""), deadline=1)
    except HTTPException as e:
        if e.status_code == 404:
            return "ok"
        return "down"
    return "ok"
