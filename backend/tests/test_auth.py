# necesitan un mongo de pruebas, como test_scryfall.py
import os

os.environ["JWT_SECRET"] = "x" * 32
os.environ["CORS_ORIGINS"] = "http://localhost:5174"
os.environ["MONGODB_URI"] = os.getenv("TEST_MONGODB_URI", "mongodb://localhost:27017")
os.environ["MONGODB_DB"] = "deckforge_test"

import pytest
from fastapi.testclient import TestClient
from pymongo import MongoClient

from app.main import app

PASSWORD = "secreta-123"


@pytest.fixture
def db():
    client = MongoClient(os.environ["MONGODB_URI"], serverSelectionTimeoutMS=2000)
    client.drop_database("deckforge_test")
    yield client.deckforge_test
    client.drop_database("deckforge_test")
    client.close()


@pytest.fixture
def api(db, monkeypatch):
    # que los tests no lancen las etl de verdad
    async def no_etl(db):
        pass

    monkeypatch.setattr("app.main.run_every_day", no_etl)
    with TestClient(app) as client:
        yield client


def register(api, username):
    data = {"username": username, "email": f"{username}@example.com", "password": PASSWORD}
    return api.post("/auth/register", json=data)


def login(api, username, password=PASSWORD):
    return api.post("/auth/login", json={"username": username, "password": password})


def headers(api, username):
    token = login(api, username).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_register_and_login(api, db):
    assert register(api, "ana").status_code == 201
    assert register(api, "ana").status_code == 409
    assert login(api, "ana").json()["role"] == "user"
    # la contraseña no se guarda tal cual
    assert db.users.find_one({"username": "ana"})["password_hash"] != PASSWORD


def test_wrong_login_is_always_the_same(api):
    register(api, "ana")
    wrong_password = login(api, "ana", "otra-cosa")
    wrong_user = login(api, "nadie", "otra-cosa")
    assert wrong_password.status_code == wrong_user.status_code == 401
    assert wrong_password.json()["error"]["message"] == wrong_user.json()["error"]["message"]


def test_refresh_until_logout(api):
    register(api, "ana")
    token = {"refresh_token": login(api, "ana").json()["refresh_token"]}

    new = api.post("/auth/refresh", json=token)
    assert new.status_code == 200
    user = api.get("/users", headers={"Authorization": f"Bearer {new.json()['access_token']}"})
    assert user.status_code == 403  # el token vale, pero no es admin

    assert api.post("/auth/logout", json=token).status_code == 204
    assert api.post("/auth/refresh", json=token).status_code == 401
    assert api.post("/auth/logout", json=token).status_code == 401


def test_a_user_only_sees_their_own_data(api):
    ana = register(api, "ana").json()["id"]
    luis = register(api, "luis").json()["id"]
    mine = headers(api, "ana")

    assert api.get(f"/users/{ana}").status_code == 401
    assert api.get(f"/users/{ana}", headers=mine).status_code == 200
    assert api.get(f"/users/{luis}", headers=mine).status_code == 403
    assert api.delete(f"/users/{luis}", headers=mine).status_code == 403
    assert api.put(f"/users/{ana}/role", json={"role": "admin"}, headers=mine).status_code == 403


def test_admin_manages_users(api, db):
    register(api, "jefe")
    ana = register(api, "ana").json()["id"]
    db.users.update_one({"username": "jefe"}, {"$set": {"role": "admin"}})
    admin = headers(api, "jefe")

    assert api.get("/users?role=user", headers=admin).json()["total"] == 1
    assert api.put(f"/users/{ana}/role", json={"role": "admin"}, headers=admin).json()["role"] == "admin"
    assert api.get("/users/noexiste", headers=admin).status_code == 404


def test_deleted_user_cannot_enter(api, db):
    ana = register(api, "ana").json()["id"]
    mine = headers(api, "ana")

    assert api.delete(f"/users/{ana}", headers=mine).status_code == 204
    assert login(api, "ana").status_code == 401
    assert api.get(f"/users/{ana}", headers=mine).status_code == 401
    assert db.users.count_documents({}) == 1  # sigue en la base de datos
