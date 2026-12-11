"""CRM: клиент по номеру машины, статистика, личная скидка, сегменты, поиск, обезличивание."""
from datetime import timedelta

import pytest
from conftest import login, make_wash

from app.core import clock
from app.db.database import SessionLocal
from app.models import Order


@pytest.fixture
def ctx(client):
    w = make_wash()
    h = login(client, w["admin"])
    client.post("/api/shifts/open", headers=h)
    return w, h


def test_customer_card_and_auto_link_by_plate(client, ctx):
    w, h = ctx
    c = client.post("/api/customers", json={"name": "Ахмад", "phone": "+992 93 512-44-10", "discount_percent": 10,
                                            "vehicles": [{"plate": "1234 ab 01", "make": "Toyota", "model": "Camry"}]},
                    headers=h).json()
    assert c["phone"] == "+992935124410" and c["vehicles"][0]["plate"] == "1234AB01"
    # Тот же номер, записанный иначе, — та же машина и тот же клиент со скидкой 10%
    o = client.post("/api/orders", json={"items": [{"service_id": w["s100"], "washer_id": w["w1"]}],
                                         "car_number": "1234AB 01"}, headers=h).json()
    assert o["customer_id"] == c["id"] and o["discount"] == 10 and o["total"] == 90
    assert o["vehicle"] == "Toyota Camry"
    look = client.get("/api/customers/lookup?plate=1234 ab 01", headers=h).json()
    assert look["known"] and look["customer"]["name"] == "Ахмад"

    client.post("/api/records", json={"washer_id": w["w1"], "service_id": w["s50"], "car_number": "1234 AB 01"},
                headers=h)
    card = client.get(f"/api/customers/{c['id']}", headers=h).json()
    assert card["visits"] == 2 and card["total"] == 140 and card["avg_check"] == 70
    assert {f["name"] for f in card["favorite_services"]} == {"Легковая", "Комплекс"}
    assert len(card["orders"]) == 2
    assert client.post("/api/customers", json={"name": "Двойник", "phone": "+992935124410"},
                       headers=h).status_code == 409


def test_search_and_segments(client, ctx):
    w, h = ctx
    a = client.post("/api/customers", json={"name": "Фаридун", "phone": "900000001",
                                            "vehicles": [{"plate": "1111 AA 01"}]}, headers=h).json()
    b = client.post("/api/customers", json={"name": "Сухроб", "phone": "900000002",
                                            "vehicles": [{"plate": "2222 BB 02"}]}, headers=h).json()
    for _ in range(3):
        client.post("/api/orders", json={"items": [{"service_id": w["s50"], "washer_id": w["w1"]}],
                                         "car_number": "1111AA01"}, headers=h)
    client.post("/api/orders", json={"items": [{"service_id": w["s50"], "washer_id": w["w1"]}],
                                     "car_number": "2222BB02"}, headers=h)
    # Делаем вид, что Сухроб был давно и первый визит тоже давно
    with SessionLocal() as db:
        for o in db.query(Order).filter(Order.customer_id == b["id"]):
            o.created_at = clock.now() - timedelta(days=90)
        for o in db.query(Order).filter(Order.customer_id == a["id"]):
            o.created_at = clock.now() - timedelta(days=40)
        db.commit()
    seg = {c["name"]: c["segment"] for c in client.get("/api/customers", headers=h).json()}
    assert seg == {"Фаридун": "regular", "Сухроб": "inactive"}
    assert [c["name"] for c in client.get("/api/customers?q=2222", headers=h).json()] == ["Сухроб"]
    assert [c["name"] for c in client.get("/api/customers?q=фари", headers=h).json()] == ["Фаридун"]
    assert [c["name"] for c in client.get("/api/customers?q=900000001", headers=h).json()] == ["Фаридун"]
    assert [c["name"] for c in client.get("/api/customers?segment=inactive", headers=h).json()] == ["Сухроб"]


def test_anonymize_keeps_money_removes_person(client, ctx):
    w, h = ctx
    c = client.post("/api/customers", json={"name": "Умед", "phone": "+992900000009", "marketing_consent": True,
                                            "vehicles": [{"plate": "5555 CC 03"}]}, headers=h).json()
    client.post("/api/orders", json={"items": [{"service_id": w["s50"], "washer_id": w["w1"]}],
                                     "car_number": "5555CC03"}, headers=h)
    assert client.post(f"/api/customers/{c['id']}/anonymize", headers=h).status_code == 204
    card = client.get(f"/api/customers/{c['id']}", headers=h).json()
    assert card["anonymized"] and card["phone"] == "" and "Умед" not in card["name"]
    assert card["vehicles"] == [] and card["marketing_consent"] is False and card["visits"] == 1
    assert client.get("/api/customers", headers=h).json() == []  # в списке его больше нет
    assert client.get("/api/reports?period=day", headers=h).json()["totals"]["total"] == 50


def test_washer_and_other_wash_cannot_see_customers(client, ctx):
    w, h = ctx
    c = client.post("/api/customers", json={"name": "Секрет", "phone": "900000077"}, headers=h).json()
    assert client.get("/api/customers", headers=login(client, w["w1_login"])).status_code == 403
    other = make_wash("Мойка Б", "b")
    hb = login(client, other["admin"])
    assert client.get(f"/api/customers/{c['id']}", headers=hb).status_code == 404
    assert client.get("/api/customers", headers=hb).json() == []
