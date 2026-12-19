from datetime import datetime, timedelta, timezone

from test_auth import api, db, headers, register


def save_recs(db, card_id, days_ago):
    date = datetime.now(timezone.utc) - timedelta(days=days_ago)
    db.card_recs.insert_one({"_id": card_id, "date": date, "cards": []})


def admin_headers(api, db):
    register(api, "jefe")
    db.users.update_one({"username": "jefe"}, {"$set": {"role": "admin"}})
    return headers(api, "jefe")


def test_stored_data(api, db):
    admin = admin_headers(api, db)
    save_recs(db, "vieja", 10)
    save_recs(db, "nueva", 1)
    data = api.get("/admin/data", headers=admin).json()["data"]

    rows = {}
    for row in data["collections"]:
        rows[row["name"]] = row
    assert rows["card_recs"]["documents"] == 2
    assert rows["card_recs"]["oldest"] < rows["card_recs"]["newest"]
    assert rows["users"]["documents"] == 1
    # las cartas no tienen fecha y aqui todavia no hay
    assert rows["cards"]["oldest"] is None
    assert rows["cards"]["documents"] == 0
    assert data["used"] > 0


def test_delete_old_card_recs(api, db):
    admin = admin_headers(api, db)
    save_recs(db, "vieja", 40)
    save_recs(db, "otra-vieja", 31)
    save_recs(db, "nueva", 2)

    old = api.get("/admin/card-recs/old?days=30", headers=admin).json()
    assert old == {"days": 30, "old": 2, "total": 3}
    response = api.delete("/admin/card-recs/old?days=30", headers=admin)
    assert response.json()["deleted"] == 2
    assert db.card_recs.distinct("_id") == ["nueva"]
    assert api.delete("/admin/card-recs/old?days=0", headers=admin).status_code == 400


def test_only_admins_see_and_delete_data(api, db):
    register(api, "ana")
    save_recs(db, "vieja", 40)
    mine = headers(api, "ana")
    assert api.get("/admin/data", headers=mine).status_code == 403
    assert api.delete("/admin/card-recs/old?days=30", headers=mine).status_code == 403
    assert db.card_recs.count_documents({}) == 1
