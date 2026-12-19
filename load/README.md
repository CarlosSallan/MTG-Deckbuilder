# Load test

[Locust](https://locust.io) against the API running with `docker compose`, with the real data on MongoDB Atlas (free
M0 plan) behind it.

## What it does

Before starting, `locustfile.py` logs in as `LOAD_USER` (it registers it the first time) and makes the deck
"Prueba de carga": the most played commander and 20 of its recommendations. Then it waits until EDHREC has the
recommendations of those cards, so that first request to EDHREC is not measured.

Each simulated user waits between 1 and 2 seconds between requests and calls these two endpoints the same number of
times:

- `GET /decks/{id}/recommendations`: the heaviest one. It reads everything EDHREC says about the commander, the cards
  it recommends and the recommendations of each card of the deck.
- `GET /cards/search`: a few searches such as `t:creature c:g` or `sol ring`, sorted by popularity.

## Run it

Set `LOAD_USER` and `LOAD_PASSWORD` in `.env`, start the project, and from the root of the repo:

```bash
docker run --rm --network host --env-file .env -v "$PWD/load:/load" -w /load python:3.13-slim sh -c \
  "pip install -q -r requirements.txt && locust -f locustfile.py --headless -u 10 -r 10 -t 60s \
  --host http://localhost:8001 --csv results/antes_10"
```

`-u` is the number of users and `-r` how many start each second. The 60 seconds include the preparation, which takes
one or two seconds once the deck exists.

## Results before the improvements (19 Dec 2026)

Same computer for Locust and the API (one uvicorn process), Atlas M0 in the cloud. No request failed.

| Users | Requests | Requests/s | Median | p95 | p99 | Max |
|---|---|---|---|---|---|---|
| 10 | 329 | 5.5 | 330 ms | 500 ms | 860 ms | 1017 ms |
| 50 | 914 | 15.4 | 1500 ms | 3000 ms | 3400 ms | 3702 ms |

By endpoint:

| Users | Endpoint | Median | p95 |
|---|---|---|---|
| 10 | `/decks/{id}/recommendations` | 350 ms | 530 ms |
| 10 | `/cards/search` | 210 ms | 350 ms |
| 50 | `/decks/{id}/recommendations` | 2000 ms | 3100 ms |
| 50 | `/cards/search` | 1200 ms | 2400 ms |

With 50 users the API stops at about 15 requests per second, when 50 users waiting 1 or 2 seconds would ask for about
30, so each request waits longer. During that test the API used about 37 % of one CPU core: it is not busy computing
but waiting for the database. The recommendations ask Atlas for the same commander data on every request, so that is
what to improve first.

The `*_stats.csv` files have the totals and the `*_stats_history.csv` files how it went second by second.
