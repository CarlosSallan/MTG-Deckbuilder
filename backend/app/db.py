import os

import pymongo
from pymongo import AsyncMongoClient
from pymongo.errors import PyMongoError

# el plan gratis de atlas son 0.5 GB, asi que lo viejo se borra solo
# 60 * 24 * 3600


def connect():
    uri = os.getenv("MONGODB_URI")
    if not uri:
        return None
    return AsyncMongoClient(uri, serverSelectionTimeoutMS=3000, timeoutMS=10000, tz_aware=True)


def get_db(client):
    name = os.getenv("MONGODB_DB")
    if not name:
        name = "deckforge"
    return client[name]


async def create_indexes(db):
    await db.users.create_index("username", unique=True)
    await db.users.create_index("email", unique=True)

    await db.refresh_tokens.create_index("token_hash", unique=True)
    await db.refresh_tokens.create_index("expires_at", expireAfterSeconds=0)

    await db.cards.create_index("name")
    await db.cards.create_index([("name", "text")])
    await db.cards.create_index("color_identity")
    await db.cards.create_index("type_line")

    # uno por dia por el etc q no se duplique
    await db.price_snapshots.create_index([("card_id", 1), ("date", 1)], unique=True)
    await db.price_snapshots.create_index("date", expireAfterSeconds=60*24*3600)
    await db.commanders.create_index([("commander_id", 1), ("date", 1)], unique=True)
    await db.commander_recs.create_index([("commander_id", 1), ("date", 1)], unique=True)
    await db.commander_recs.create_index("date", expireAfterSeconds=60*24*3600)

    await db.decks.create_index([("owner_id", 1), ("name", 1)], unique=True)
    await db.etl_runs.create_index("started_at")
    # sparse para evitar los null
    await db.etl_runs.create_index("request_key", unique=True, sparse=True)
    await db.usage.create_index("ts")


async def get_status(client):
    if client is None:
        return "not configured"
    try:
        with pymongo.timeout(3):
            await client.admin.command("ping")
        return "ok"
    except PyMongoError:
        return "down"
