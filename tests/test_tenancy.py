"""Изоляция моек: админ одной мойки не видит и не меняет данные другой."""
from conftest import add_car, login, make_wash


def test_admin_cannot_touch_other_wash(client):
    a = make_wash("Мойка А", "a")
    b = make_wash("Мойка Б", "b")
    ha, hb = login(client, a["admin"]), login(client, b["admin"])
    client.post("/api/shifts/open", headers=ha)
    client.post("/api/shifts/open", headers=hb)
    rec_b = add_car(client, hb, b["w1"], b["s50"])

    # Чужой мойщик и чужая услуга — «не найдено»
    r = client.post("/api/records", json={"washer_id": b["w1"], "service_id": a["s50"]}, headers=ha)
    assert r.status_code == 404
    r = client.post("/api/records", json={"washer_id": a["w1"], "service_id": b["s50"]}, headers=ha)
    assert r.status_code == 404
    # Чужую запись не удалить и не увидеть
    assert client.delete(f"/api/records/{rec_b['id']}", headers=ha).status_code == 404
    assert client.get("/api/records", headers=ha).json() == []
    assert client.get(f"/api/records?shift_id={rec_b['shift_id']}", headers=ha).json() == []
    # Чужие мойщики, цены, аванс чужому мойщику
    assert {x["id"] for x in client.get("/api/washers", headers=ha).json()} == {a["w1"], a["w2"]}
    assert client.patch(f"/api/washers/{b['w1']}", json={"percent": 99}, headers=ha).status_code == 404
    assert client.patch(f"/api/prices/{b['s50']}", json={"price": 1}, headers=ha).status_code == 404
    assert client.post("/api/advances", json={"washer_id": b["w1"], "amount": 10}, headers=ha).status_code == 404
    # Отчёт и касса — только свои
    assert client.get("/api/reports?period=day", headers=ha).json()["totals"]["cars"] == 0
    assert client.get("/api/reports?period=day", headers=hb).json()["totals"]["cars"] == 1
    assert client.get(f"/api/reports?period=shift&shift_id={rec_b['shift_id']}", headers=ha).status_code == 404
    assert client.get("/api/audit", headers=ha).json()[0]["kind"] == "shift_opened"


def test_washer_sees_only_own_money(client):
    a = make_wash()
    h = login(client, a["admin"])
    client.post("/api/shifts/open", headers=h)
    add_car(client, h, a["w1"], a["s100"])
    add_car(client, h, a["w2"], a["s50"])
    me = client.get("/api/reports/me", headers=login(client, a["w1_login"])).json()
    assert me["today"]["cars"] == 1 and me["today"]["earned"] == 60
    assert all(r["washer_id"] == a["w1"] for r in me["records"])
