import os
import random
import time

import requests
from locust import HttpUser, between, events, task

USER = os.getenv("LOAD_USER", "carga")
PASSWORD = os.getenv("LOAD_PASSWORD", "")
DECK_NAME = "Prueba de carga"
DECK_CARDS = 20
SEARCHES = ["t:creature c:g", "sol ring", "o:draw t:instant", "t:legendary", "cmc<=2 t:artifact", "dragon"]

# lo comparten todos los usuarios de locust: un solo login, un solo mazo
shared = {}


def get_token(host):
    data = {"username": USER, "password": PASSWORD}
    response = requests.post(f"{host}/auth/login", json=data, timeout=10)
    if response.status_code == 401:
        # la primera vez el usuario no existe
        new_user = {"username": USER, "email": f"{USER}@example.com", "password": PASSWORD}
        requests.post(f"{host}/auth/register", json=new_user, timeout=10).raise_for_status()
        response = requests.post(f"{host}/auth/login", json=data, timeout=10)
    response.raise_for_status()
    return response.json()["access_token"]


def get_deck(host, headers):
    # un mazo con el comandante mas jugado y 20 de sus recomendaciones
    for deck in requests.get(f"{host}/decks", headers=headers, timeout=10).json()["decks"]:
        if deck["name"] == DECK_NAME:
            return deck["id"]
    commander = requests.get(f"{host}/commanders?limit=1", headers=headers, timeout=10).json()["commanders"][0]
    deck = requests.post(f"{host}/decks", json={"name": DECK_NAME, "commander_id": commander["id"]}, headers=headers, timeout=10)
    deck.raise_for_status()
    deck_id = deck.json()["id"]
    url = f"{host}/decks/{deck_id}/recommendations?limit={DECK_CARDS}"
    for card in requests.get(url, headers=headers, timeout=30).json()["data"]:
        requests.post(f"{host}/decks/{deck_id}/cards", json={"card_id": card["id"]}, headers=headers, timeout=10)
    return deck_id


def wait_for_edhrec(host, headers, deck_id):
    # las cartas nuevas se piden a edhrec la primera vez, eso no lo queremos medir
    for _ in range(60):
        url = f"{host}/decks/{deck_id}/recommendations"
        if requests.get(url, headers=headers, timeout=30).json()["meta"]["pending"] == 0:
            return
        time.sleep(2)
    raise RuntimeError("edhrec sigue con cartas pendientes")


@events.test_start.add_listener
def prepare(environment, **kwargs):
    if not PASSWORD:
        raise RuntimeError("falta LOAD_PASSWORD")
    host = environment.host
    headers = {"Authorization": f"Bearer {get_token(host)}"}
    deck_id = get_deck(host, headers)
    wait_for_edhrec(host, headers, deck_id)
    shared["headers"] = headers
    shared["deck_id"] = deck_id


class Player(HttpUser):
    # alguien que mira el mazo y busca cartas, con una pausa entre clic y clic
    wait_time = between(1, 2)

    @task
    def recommendations(self):
        url = f"/decks/{shared['deck_id']}/recommendations?currency=eur"
        self.client.get(url, headers=shared["headers"], name="/decks/{id}/recommendations")

    @task
    def search(self):
        params = {"q": random.choice(SEARCHES), "sort": "popularity"}
        self.client.get("/cards/search", params=params, headers=shared["headers"], name="/cards/search")
