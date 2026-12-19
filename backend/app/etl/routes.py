import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from fastapi.responses import StreamingResponse

from app.auth import database, only_admin
from app.ingestion import client as ingestion


router = APIRouter(prefix="/etl", tags=["etl"], dependencies=[Depends(only_admin)])

SourceName = Literal["scryfall", "edhrec", "edhrec_on_demand"]


def to_json(run):
    run["id"] = run.pop("_id")
    return run


@router.get("/runs/{run_id}")
async def get_run(run_id: str = Path(max_length=64)):
    return ingestion.to_json(await ingestion.get_run(run_id))


async def send_events(stream, event):
    # server-sent events: cada evento es "data: ..." y una linea en blanco
    try:
        while event is not None:
            yield f"data: {json.dumps(event)}\n\n"
            event = await ingestion.next_event(stream)
    except HTTPException as e:
        yield f"event: error\ndata: {json.dumps({'message': e.detail})}\n\n"
    finally:
        # si la web se va dejamos de escuchar al servicio
        stream.cancel()


@router.get("/runs/{run_id}/watch")
async def watch_run(run_id: str = Path(max_length=64)):
    stream = ingestion.watch_run(run_id)
    # el primero lo esperamos aqui, asi un 404 o un 503 sale como siempre
    first = await ingestion.next_event(stream)
    headers = {"Cache-Control": "no-cache"}
    return StreamingResponse(send_events(stream, first), media_type="text/event-stream", headers=headers)


@router.post("/{source}/run", status_code=202)
async def run_etl(source: SourceName):
    run = await ingestion.start_run(source)
    return {"run_id": run.run_id, "status": run.status}


@router.get("/{source}/results")
async def last_result(source: SourceName, db=Depends(database)):
    run = await db.etl_runs.find_one({"source": source}, sort=[("started_at", -1)])
    if run is None:
        raise HTTPException(404, "todavia no se ha lanzado")
    return to_json(run)


@router.get("/{source}/history")
async def history(
    source: SourceName,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db=Depends(database),
):
    total = await db.etl_runs.count_documents({"source": source})
    cursor = db.etl_runs.find({"source": source}).sort("started_at", -1).skip((page - 1) * limit).limit(limit)
    runs = []
    async for run in cursor:
        runs.append(to_json(run))
    return {"page": page, "limit": limit, "total": total, "runs": runs}
