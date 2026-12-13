from typing import Literal

from fastapi import APIRouter, Depends, HTTPException

from app.auth import database, optional_user
from app.etl.runs import start_run


async def only_admin(user=Depends(optional_user)):
    if user is None:
        raise HTTPException(401, "hay que iniciar sesion", headers={"WWW-Authenticate": "Bearer"})
    if user["role"] != "admin":
        raise HTTPException(403, "solo para admins")


router = APIRouter(prefix="/etl", tags=["etl"], dependencies=[Depends(only_admin)])

SourceName = Literal["scryfall"]


@router.post("/{source}/run", status_code=202)
async def run_etl(source: SourceName, db=Depends(database)):
    run_id = await start_run(db, source)
    if run_id is None:
        raise HTTPException(409, "esta etl ya esta en marcha")
    return {"run_id": run_id, "status": "running"}
