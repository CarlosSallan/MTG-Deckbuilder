import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from pymongo.errors import PyMongoError
from starlette.exceptions import HTTPException

from app import alerts, analytics, auth, cards, commanders, decks, docs, prices, security, storage, trends, usage, users
from app.db import connect, create_indexes, get_db, get_status
from app.errors import error_response
from app.etl.routes import router as etl_router
from app.etl.runs import get_sources
from app.ingestion import client as ingestion
from app.logs import log_requests, request_id, setup_logging

setup_logging()
logger = logging.getLogger("deckforge")


@asynccontextmanager
async def lifespan(app):
    client = connect()
    app.state.client = client
    # las etl van en el servicio de ingesta, aqui solo le llamamos
    ingestion.open_channel()
    if client:
        try:
            await create_indexes(get_db(client))
        except PyMongoError as e:
            # si no hay base de datos arranca igual
            logger.warning("Could not create the indexes: %s", type(e).__name__)
        saver = asyncio.create_task(usage.save_every(get_db(client)))
    yield
    await ingestion.close_channel()
    if client:
        saver.cancel()
        await usage.save_pending(get_db(client))
        await client.close()


app = FastAPI(title="DeckForge API", version="0.1.0", lifespan=lifespan)

origins = os.getenv("CORS_ORIGINS")

app.middleware("http")(log_requests)
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins.split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(cards.router)
app.include_router(commanders.router)
app.include_router(decks.router)
app.include_router(analytics.router)
app.include_router(prices.router)
app.include_router(trends.router)
app.include_router(alerts.router)
app.include_router(usage.router)
app.include_router(storage.router)
app.include_router(etl_router)


def get_schema():
    # /docs con las explicaciones y los ejemplos
    if app.openapi_schema is None:
        app.openapi_schema = docs.make_schema(app)
    return app.openapi_schema


app.openapi = get_schema


# he echo que todos los errores salgan con el mismo formato lo tienes en errors.py


@app.exception_handler(HTTPException)
async def http_error(request, exc):
    return error_response(exc.status_code, exc.detail, request_id.get(), exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return error_response(400, exc.errors(), request_id.get())


@app.exception_handler(PyMongoError)
async def database_error(request, exc):
    logger.error("Database error: %s", type(exc).__name__)
    return error_response(503, "base de datos no disponible ", request_id.get())


@app.get("/health")
async def health():
    database = await get_status(app.state.client)
    service = await ingestion.get_status()
    if database != "ok":
        # si no hay base de datos no miramos las fuentes
        return {"status": "degraded", "database": database, "ingestion": service, "sources": {}}

    status = "ok"
    if service != "ok":
        status = "degraded"
    sources = await get_sources(get_db(app.state.client))
    for source in sources.values():
        if source["status"] not in ["ok", "partial"]:
            status = "degraded"
    return {"status": status, "database": database, "ingestion": service, "sources": sources}
