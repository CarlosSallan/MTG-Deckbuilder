from fastapi.openapi.utils import get_openapi

from app import examples

DESCRIPTION = (
    "Commander decks with data from Scryfall and EDHREC. In `meta`, `stale` is data older than 2 days and `pending` "
    "the cards still being asked to EDHREC."
)

ROUTES = {
    "POST /auth/register": "Creates a user.",
    "POST /auth/login": "Logs in and returns the tokens.",
    "POST /auth/refresh": "New access token with the refresh token.",
    "POST /auth/logout": "Logs out.",
    "GET /users": "List of users (admin).",
    "GET /users/{user_id}": "A user. You can only see yourself unless you are admin.",
    "PUT /users/{user_id}": "Changes the username, email or password.",
    "DELETE /users/{user_id}": "Deletes the user (it is only marked as deleted).",
    "PUT /users/{user_id}/role": "Changes the role (admin).",
    "GET /cards/search": "Searches cards. `q` accepts things like `t:creature c:g cmc<=2`, the rest goes to `ignored`.",
    "GET /cards/autocomplete": "Card names that start with `q`.",
    "GET /cards/{card_id}": "A card. `edhrec_rank` is how popular it is on EDHREC (1 is the most played).",
    "GET /commanders": "Top 100 commanders of EDHREC. `rank` is the position and `num_decks` the decks that use it.",
    "GET /commanders/{commander_id}": "A commander of the top 100.",
    "GET /decks": "Your decks.",
    "POST /decks": "Creates an empty deck with a commander.",
    "GET /decks/{deck_id}": "A deck with its cards and its price.",
    "PUT /decks/{deck_id}": "Renames the deck.",
    "DELETE /decks/{deck_id}": "Deletes the deck.",
    "POST /decks/{deck_id}/cards": "Adds a card, checking the Commander rules (colors, one copy, 100 cards).",
    "PUT /decks/{deck_id}/cards/{card_id}": "Changes the copies of a card (only basic lands can have more than 1).",
    "DELETE /decks/{deck_id}/cards/{card_id}": "Removes a card from the deck.",
    "GET /decks/{deck_id}/recommendations": (
        "Cards to add to the deck. `inclusion` is the share of decks of the commander that play the card, `synergy` "
        "how much more it is played with this commander, `matches` with how many cards of your deck it goes well and "
        "`score` (0 to 1) is 50 % the commander and 50 % your deck."
    ),
    "GET /decks/{deck_id}/analysis": (
        "Compares your deck with the average deck of the commander: types, mana curve and average cmc. `difference` "
        "is your deck minus the average."
    ),
    "GET /cards/{card_id}/recommendations": (
        "Cards that go well with this one. `lift` is how many times more they are together than by chance and `score` "
        "is inclusion x log2(lift)."
    ),
    "GET /decks/{deck_id}/price": (
        "Price of the deck each day. `change` is the difference between the first and the last day, and `estimated` "
        "the cards that had no price that day."
    ),
    "GET /analytics/commanders/trends": (
        "How the top commanders change: `rank_change` (positive is going up), the % change of decks and price, and "
        "the correlation `r` (-1 to 1) between popularity and price."
    ),
    "GET /analytics/cards/{card_id}/trend": "Price and popularity of a card each day, and the correlation of both.",
    "GET /analytics/alerts": "Cards of your decks that were banned or changed their price more than `threshold` %.",
    "GET /admin/usage": "Use of the API (admin): requests, errors and time (median and p95) by route, user and day.",
    "GET /admin/data": "Size of each collection and how much of the 512 MB of Atlas is used (admin).",
    "GET /admin/card-recs/old": "How many card recommendations are older than `days` (admin).",
    "DELETE /admin/card-recs/old": "Deletes the card recommendations older than `days` (admin).",
    "GET /etl/runs/{run_id}": "A run of an ETL (gRPC GetRun): `fetched` read, `stored` saved and `errors`.",
    "GET /etl/runs/{run_id}/watch": "Progress of a run as server-sent events (gRPC WatchRun).",
    "POST /etl/{source}/run": "Starts an ETL (gRPC StartRun).",
    "GET /etl/{source}/results": "Last run of a source.",
    "GET /etl/{source}/history": "Runs of a source.",
    "GET /health": "Status of the database, the ingestion service and the sources.",
}

EXAMPLES = {
    "GET /users": examples.USERS,
    "GET /cards/search": examples.SEARCH,
    "GET /cards/autocomplete": examples.AUTOCOMPLETE,
    "GET /cards/{card_id}": examples.CARD,
    "GET /commanders": examples.COMMANDERS,
    "GET /commanders/{commander_id}": examples.COMMANDER,
    "GET /decks": examples.DECKS,
    "POST /decks": examples.DECK,
    "GET /decks/{deck_id}": examples.DECK,
    "PUT /decks/{deck_id}": examples.DECK,
    "POST /decks/{deck_id}/cards": examples.DECK,
    "PUT /decks/{deck_id}/cards/{card_id}": examples.DECK,
    "DELETE /decks/{deck_id}/cards/{card_id}": examples.DECK,
    "GET /decks/{deck_id}/recommendations": examples.RECOMMENDATIONS,
    "GET /decks/{deck_id}/analysis": examples.ANALYSIS,
    "GET /cards/{card_id}/recommendations": examples.CARD_RECOMMENDATIONS,
    "GET /decks/{deck_id}/price": examples.PRICE,
    "GET /analytics/commanders/trends": examples.COMMANDER_TRENDS,
    "GET /analytics/cards/{card_id}/trend": examples.CARD_TREND,
    "GET /analytics/alerts": examples.ALERTS,
    "GET /admin/usage": examples.USAGE,
    "GET /admin/data": examples.DATA,
    "GET /admin/card-recs/old": examples.OLD_CARD_RECS,
    "DELETE /admin/card-recs/old": examples.DELETED_CARD_RECS,
    "GET /etl/runs/{run_id}": examples.RUN,
    "GET /etl/runs/{run_id}/watch": examples.WATCH,
    "POST /etl/{source}/run": examples.RUN_STARTED,
    "GET /etl/{source}/results": examples.RUN,
    "GET /etl/{source}/history": examples.HISTORY,
    "GET /health": examples.HEALTH,
}

MODELS = {
    "RegisterData": {"username": "ana", "email": "ana@example.com", "password": "secreta-123"},
    "LoginData": {"username": "ana", "password": "secreta-123"},
    "RefreshData": {"refresh_token": "Xk2v9QeTnB4wLm7rYp1sDf6hJz3cVb8n"},
    "UserChanges": {"email": "ana.garcia@example.com"},
    "RoleChange": {"role": "admin"},
    "NewDeck": {"name": "Mi mazo", "commander_id": "3268251a-8292-44f9-9267-c961b182f739"},
    "DeckName": {"name": "Y'shtola control"},
    "NewCard": {"card_id": "324824cb-f938-401c-b9b5-d8908b431ef0", "qty": 1},
    "CardQty": {"qty": 10},
    "UserOut": examples.USER,
    "TokensOut": examples.TOKENS,
    "AccessOut": examples.ACCESS,
}


def add_example(operation, example):
    for code, response in operation["responses"].items():
        # solo en la que va bien
        if not code.startswith("2"):
            continue
        if isinstance(example, str):
            # los eventos de WatchRun no son json
            response["content"] = {"text/event-stream": {"example": example}}
        else:
            response["content"]["application/json"]["example"] = example


def make_schema(app):
    schema = get_openapi(title=app.title, version=app.version, description=DESCRIPTION, routes=app.routes)
    for path, methods in schema["paths"].items():
        for method, operation in methods.items():
            name = method.upper() + " " + path
            # fastapi pone un 422, pero los datos mal enviados salen como 400 con nuestro formato
            operation["responses"].pop("422", None)
            operation["responses"].update(examples.ERRORS)
            if name in ROUTES:
                operation["description"] = ROUTES[name]
            if name in EXAMPLES:
                add_example(operation, EXAMPLES[name])
    for name, example in MODELS.items():
        schema["components"]["schemas"][name]["examples"] = [example]
    return schema
