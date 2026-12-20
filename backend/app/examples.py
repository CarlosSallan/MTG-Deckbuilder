ERROR = {"error": {"code": "not_found", "message": "la carta no existe", "request_id": "45f3e24980f04405"}}
ERRORS = {
    "4XX": {"description": "Error, todos tienen este formato", "content": {"application/json": {"example": ERROR}}},
    "5XX": {"description": "La base de datos o el servicio de ingesta no van", "content": {"application/json": {}}},
}

SOURCES = [
    {"source": "edhrec", "updated_at": "2026-12-20T00:00:00+00:00", "stale": False},
    {"source": "scryfall", "updated_at": "2026-12-20T00:00:00+00:00", "stale": False},
]

# cartas
CARD = {
    "id": "324824cb-f938-401c-b9b5-d8908b431ef0",
    "name": "Snuff Out",
    "mana_cost": "{3}{B}",
    "cmc": 4.0,
    "type_line": "Instant",
    "color_identity": ["B"],
    "commander_legality": "legal",
    "edhrec_rank": 641,
    "price_usd": 5.38,
    "price_eur": 7.82,
}
SEARCH = {"page": 1, "limit": 20, "total": 1, "ignored": [], "cards": [CARD]}
AUTOCOMPLETE = {"cards": [{"name": "Sol Ring", "id": "6ad8011d-3471-4369-9d68-b264cc027487"}]}
CARD_RECOMMENDATIONS = {
    "data": [
        {
            "id": "47bce63e-8edb-43c1-b273-4b86da5c616b",
            "name": "Lyse Hext",
            "type_line": "Legendary Creature — Human Rebel Monk",
            "price_usd": 0.3,
            "inclusion": 0.486,
            "lift": 16.33,
            "num_decks": 27894,
            "score": 1.9582,
        },
    ],
    "meta": {"limit": 10, "total": 50, "sources": SOURCES, "missing": [], "pending": 0},
}

# comandantes
COMMANDER = {
    "id": "3268251a-8292-44f9-9267-c961b182f739",
    "name": "Y'shtola, Night's Blessed",
    "type_line": "Legendary Creature — Cat Warlock",
    "color_identity": ["B", "U", "W"],
    "price_usd": 4.73,
    "rank": 1,
    "num_decks": 63483,
}
COMMANDERS = {"page": 1, "limit": 20, "total": 100, "date": "2026-12-20T00:00:00+00:00", "commanders": [COMMANDER]}

# mazos
DECKS = {
    "decks": [
        {
            "id": "6b26990fef592001ac4337f3",
            "name": "Prueba de carga",
            "commander": "Y'shtola, Night's Blessed",
            "color_identity": ["B", "U", "W"],
            "total_cards": 21,
        },
    ],
}
DECK = {
    "id": "6b26990fef592001ac4337f3",
    "name": "Prueba de carga",
    "commander": COMMANDER,
    "cards": [{**CARD, "qty": 1}],
    "total_cards": 21,
    "price_usd": 21.15,
}
RECOMMENDATIONS = {
    "data": [
        {
            "id": "63c1ac21-e3d8-40c2-8c09-3f31c52992ef",
            "name": "Vindicate",
            "type_line": "Sorcery",
            "price_usd": 0.29,
            "inclusion": 0.4962,
            "synergy": 0.3813,
            "num_decks": 31502,
            "matches": 9,
            "score": 0.8626,
        },
    ],
    "meta": {"page": 1, "limit": 20, "total": 288, "sources": SOURCES, "missing": [], "pending": 0},
}
ANALYSIS = {
    "data": {
        "average_cmc": {"deck": 2.5, "average": 3.03, "difference": -0.53},
        "types": [{"type": "creatures", "deck": 3, "average": 15, "difference": -12}],
        "curve": [{"cmc": 2, "deck": 5, "average": 13, "difference": -8}],
    },
    "meta": {"sources": SOURCES, "missing": [], "pending": 0},
}
PRICE = {
    "data": {
        "currency": "usd",
        "price": 21.15,
        "change": 0.48,
        "change_percent": 2.32,
        "history": [{"date": "2026-12-13", "price": 20.67, "estimated": 0}],
        "cards": [{"id": CARD["id"], "name": "Snuff Out", "qty": 1, "price": 5.38, "change": 0.56}],
    },
    "meta": {"available_from": "2026-12-13", "available_to": "2026-12-20", "missing_days": [], "without_price": []},
}

# tendencias y alertas
COMMANDER_TRENDS = {
    "data": {
        "currency": "usd",
        "correlation": {
            "decks_vs_price": {"r": 0.107, "n": 100},
            "decks_change_vs_price_change": {"r": 0.086, "n": 100},
        },
        "commanders": [
            {
                "id": COMMANDER["id"],
                "name": COMMANDER["name"],
                "rank": 1,
                "rank_change": 0,
                "num_decks": 63483,
                "decks_change_percent": 1.59,
                "price": 4.73,
                "price_change_percent": -0.84,
            },
        ],
    },
    "meta": {"page": 1, "limit": 20, "total": 100, "sources": SOURCES, "missing": []},
}
CARD_TREND = {
    "data": {
        "id": CARD["id"],
        "name": "Snuff Out",
        "price": 5.38,
        "price_change_percent": 11.62,
        "num_decks": 81160,
        "decks_change_percent": 1.62,
        "correlation": {"r": 0.631, "n": 8},
        "history": [{"date": "2026-12-13", "price": 4.82, "commanders": 7, "num_decks": 79870, "inclusion": 0.2776}],
    },
    "meta": {"sources": SOURCES, "missing": []},
}
ALERTS = {
    "data": [
        {
            "type": "price_up",
            "old_price": 4.82,
            "new_price": 5.38,
            "change_percent": 11.62,
            "card": {"id": CARD["id"], "name": "Snuff Out"},
            "decks": [{"id": "6b26990fef592001ac4337f3", "name": "Prueba de carga"}],
        },
    ],
    "meta": {"days": 7, "threshold": 10, "currency": "usd", "missing": []},
}

HEALTH = {
    "status": "ok",
    "database": "ok",
    "ingestion": "ok",
    "sources": {
        "scryfall": {"status": "ok", "last_success": "2026-12-20T16:56:14+00:00", "last_error": None},
        "edhrec": {"status": "ok", "last_success": "2026-12-20T16:57:56+00:00", "last_error": None},
    },
}

# usuarios, inventados
USER = {"id": "6b2551e3c41f7a0d9e3b2a10", "username": "ana", "email": "ana@example.com", "role": "user"}
USERS = {"page": 1, "limit": 20, "total": 1, "users": [USER]}
ACCESS = {"access_token": "eyJhbGciOiJIUzI1NiIs...", "token_type": "bearer", "expires_in": 900, "role": "user"}
TOKENS = {**ACCESS, "refresh_token": "Xk2v9QeTnB4wLm7rYp1sDf6hJz3cVb8n"}

# etl
RUN_STARTED = {"run_id": "78435b1548df4e71aa9b2a985ed5347e", "status": "running"}
RUN = {
    "id": "78435b1548df4e71aa9b2a985ed5347e",
    "source": "edhrec",
    "status": "ok",
    "fetched": 101,
    "stored": 101,
    "errors": [],
    "started_at": "2026-12-20T16:56:14+00:00",
    "finished_at": "2026-12-20T16:57:56+00:00",
}
HISTORY = {"page": 1, "limit": 20, "total": 9, "runs": [RUN]}
WATCH = 'data: {"id": "78435b1548df4e71aa9b2a985ed5347e", "status": "running", "fetched": 40, "total": 101}\n\n'

# admin
USAGE = {
    "data": {
        "total": {"requests": 5350, "client_errors": 14, "server_errors": 0, "error_rate": 0.0026, "median_ms": 628.8},
        "routes": [{"method": "GET", "route": "/cards/search", "requests": 2633, "error_rate": 0.0008}],
        "users": [],
        "days": [],
    },
}
DATA = {
    "data": {
        "collections": [{"name": "card_recs", "documents": 37, "size": 265043, "oldest": "2026-12-14T00:00:00+00:00"}],
        "used": 178257920,
        "limit": 536870912,
    },
}
OLD_CARD_RECS = {"days": 30, "old": 12, "total": 37}
DELETED_CARD_RECS = {"days": 30, "deleted": 12}
