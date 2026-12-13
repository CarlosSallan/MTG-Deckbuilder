from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth import database, optional_user
from app.etl.runs import start_run


async def only_admin(user=Depends(optional_user)):
    if user is None:
        raise HTTPException(401, "hay que iniciar sesion", headers={"WWW-Authenticate": "Bearer"})
    if user["role"] != "admin":
        raise HTTPException(403, "solo para admins")


router = APIRouter(prefix="/etl", tags=["etl"], dependencies=[Depends(only_admin)])

SourceName = Literal["scryfall", "edhrec"]


def to_json(run):
    run["id"] = run.pop("_id")
    return run


@router.post("/{source}/run", status_code=202)
async def run_etl(source: SourceName, db=Depends(database)):
    run_id = await start_run(db, source)
    if run_id is None:
        raise HTTPException(409, "esta etl ya esta en marcha")
    return {"run_id": run_id, "status": "running"}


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
