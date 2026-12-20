# DeckForge

Commander (EDH) deck builder with card recommendations. Project 2 (Web Services), Distributed Computing 2026/27.

It joins two sources: **Scryfall** (cards, images, prices and art tags) and **EDHREC** (what people play with each
commander and with each card).

| Folder | What there is |
|---|---|
| `backend/` | REST API with FastAPI (users and roles with JWT, card search, decks and analytics) and the ingestion service with the ETLs, that the API calls through gRPC |
| `frontend/` | Web with React and Vite: log in, my decks, deck editor, top commanders and card search |

## Run it

You need Docker and a MongoDB Atlas cluster (the free plan is enough). Your IP has to be in the Atlas access list.

1. Copy the template and fill in `MONGODB_URI`, `JWT_SECRET` and `INGESTION_SECRET` (any text of 32 characters or
   more, for example the output of `openssl rand -hex 32`; use a different one for each):

   ```bash
   cp .env.example .env
   ```

2. Start everything:

   ```bash
   docker compose up --build
   ```

- Web: http://localhost:5174
- API docs: http://localhost:8001/docs
- Status of the database and the sources: http://localhost:8001/health

It starts three containers: `web`, `api` and `ingestion`. The ingestion service has no open port: only the API can
reach it, inside the Docker network.

The database can be empty: the ingestion service loads the cards and the commanders by itself when it starts, and it
takes about 3 minutes. After that it loads them once a day, at 11:00 UTC. If it starts before that hour with an empty database, an
admin can start the load by hand.

## First admin

Only an admin can create another admin, so the first one is made with a command. Create the account in the web and then:

```bash
docker compose exec api python -m app.make_admin <user name>
```

## Example calls

```bash
API=http://localhost:8001

# create an account and log in
curl -X POST $API/auth/register -H "Content-Type: application/json" \
  -d '{"username": "ana", "email": "ana@example.com", "password": "a-long-password"}'
curl -X POST $API/auth/login -H "Content-Type: application/json" \
  -d '{"username": "ana", "password": "a-long-password"}'

# with the access_token of the login
TOKEN=...
curl "$API/cards/search?q=t:dragon+c:r" -H "Authorization: Bearer $TOKEN"
curl "$API/decks/<deck id>/recommendations?category=creatures&max_price=5" -H "Authorization: Bearer $TOKEN"
curl "$API/decks/<deck id>/analysis" -H "Authorization: Bearer $TOKEN"

curl "$API/decks/<deck id>/price?from=2026-12-13&currency=eur" -H "Authorization: Bearer $TOKEN"
curl "$API/analytics/commanders/trends?colors=G&sort=rising" -H "Authorization: Bearer $TOKEN"
curl "$API/analytics/cards/<card id>/trend" -H "Authorization: Bearer $TOKEN"
curl "$API/analytics/alerts?days=7&threshold=20" -H "Authorization: Bearer $TOKEN"

# only for admins: start an ETL, see how it went and the usage of the API
curl -X POST $API/etl/scryfall/run -H "Authorization: Bearer $TOKEN"
curl $API/etl/runs/<run id> -H "Authorization: Bearer $TOKEN"
curl $API/etl/scryfall/history -H "Authorization: Bearer $TOKEN"
curl "$API/admin/usage?from=2026-12-18" -H "Authorization: Bearer $TOKEN"
```

## Ingestion service (gRPC)

The ETLs run in their own container. The contract is `backend/app/ingestion/ingestion.proto` (package
`deckforge.ingestion.v1`), and the code of both sides is generated from it when the image is built.

- `StartRun` starts an ETL. Sending the same `request_key` again returns the same run instead of starting another one.
- `GetRun` returns a run.
- Every call from the API waits 5 seconds at most (1 second to ask EDHREC for a missing commander or card), and sends
  `INGESTION_SECRET` as metadata. Without it the service answers `UNAUTHENTICATED`.
- If the service is down, the API keeps serving the saved data, stops asking it for 30 seconds, and `/health` shows
  `"ingestion": "down"`.

The API turns the gRPC errors into HTTP codes in one place, `backend/app/ingestion/client.py`:

| gRPC | HTTP |
|---|---|
| `INVALID_ARGUMENT` | 400 |
| `NOT_FOUND` | 404 |
| `ALREADY_EXISTS` (that ETL is already running) | 409 |
| `UNAVAILABLE` | 503 |
| `DEADLINE_EXCEEDED` | 504 |
| any other, such as `UNAUTHENTICATED` | 502 |

## Tests

They need a MongoDB on port 27017 and they never call the real APIs.

```bash
docker run -d --rm -p 27017:27017 mongo:8.0
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements-dev.txt
cd backend
../.venv/bin/python -m grpc_tools.protoc -I . --python_out=. --grpc_python_out=. app/ingestion/ingestion.proto
../.venv/bin/pytest
```

Card data and images from Scryfall; recommendation statistics from EDHREC.
