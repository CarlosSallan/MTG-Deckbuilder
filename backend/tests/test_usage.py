from test_auth import api, db, headers, register


def test_usage_by_route_and_user(api, db):
    register(api, "jefe")
    register(api, "ana")
    db.users.update_one({"username": "jefe"}, {"$set": {"role": "admin"}})
    mine = headers(api, "ana")

    api.get("/decks", headers=mine)
    api.get("/decks/no-existe", headers=mine)
    api.get("/decks")
    response = api.get("/admin/usage", headers=headers(api, "jefe"))
    assert response.status_code == 200
    usage = response.json()["data"]

    # la ruta con {deck_id}, no con el id que se pidio
    routes = {}
    for row in usage["routes"]:
        routes[(row["method"], row["route"])] = row
    assert routes[("GET", "/decks/{deck_id}")]["client_errors"] == 1
    assert routes[("GET", "/decks")]["requests"] == 2
    assert routes[("GET", "/decks")]["error_rate"] == 0.5

    names = []
    for row in usage["users"]:
        names.append(row["username"])
    assert "ana" in names
    assert usage["total"]["requests"] >= 7
    assert len(usage["days"]) == 1


def test_only_admins_see_the_usage(api):
    register(api, "ana")
    assert api.get("/admin/usage", headers=headers(api, "ana")).status_code == 403
    assert api.get("/admin/usage").status_code == 401
