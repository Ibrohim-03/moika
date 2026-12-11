"""Кабинет клиента: регистрация, вход, выбор мойки, запись; клиент и сотрудник не путаются."""
from datetime import timedelta

import pytest
from conftest import login, make_wash

from app.core import clock

TOMORROW = (clock.today() + timedelta(days=1)).isoformat()


def client_login(client, phone="+992 90 111 22 33", password="client123"):
    r = client.post("/api/client/login", json={"phone": phone, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def setup(client):
    a, b = make_wash("Мойка А", "a"), make_wash("Мойка Б", "b")
    ha = login(client, a["admin"])
    client.patch("/api/wash/settings", json={"booking_enabled": True, "open_time": "09:00", "close_time": "12:00",
                                              "address": "ул. Рудаки 1"}, headers=ha)
    r = client.post("/api/client/register", json={"name": "Сино", "phone": "+992 90 111 22 33",
                                                  "password": "client123", "consent": True})
    assert r.status_code == 201
    return a, b, ha, {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_register_login_and_me(client, setup):
    _, _, _, hc = setup
    assert client.get("/api/client/me", headers=hc).json()["phone"] == "+992901112233"
    dup = client.post("/api/client/register", json={"name": "Двойник", "phone": "992901112233", "password": "other123"})
    assert dup.status_code == 409
    assert client.post("/api/client/login", json={"phone": "+992901112233", "password": "bad"}).status_code == 401
    client_login(client, phone="992 90 111-22-33")  # телефон пишут как угодно


def test_client_and_staff_tokens_do_not_mix(client, setup):
    a, _, ha, hc = setup
    assert client.get("/api/washers", headers=hc).status_code == 401      # клиент не сотрудник
    assert client.get("/api/auth/me", headers=hc).status_code == 401
    assert client.get("/api/client/me", headers=ha).status_code == 401    # админ не клиент
    # Клиент не может войти через форму сотрудников и наоборот
    assert client.post("/api/auth/login", data={"username": "+992901112233", "password": "client123"}).status_code == 401
    assert client.post("/api/client/login", json={"phone": a["admin"], "password": "secret123"}).status_code == 401


def test_only_washes_with_booking_are_listed(client, setup):
    a, _, _, hc = setup
    washes = client.get("/api/client/washes", headers=hc).json()
    assert [w["name"] for w in washes] == ["Мойка А"] and washes[0]["price_from"] == 50
    detail = client.get(f"/api/client/washes/{a['wash']}", headers=hc).json()
    assert detail["address"] == "ул. Рудаки 1" and len(detail["services"]) == 2
    b_id = a["wash"] + 1
    assert client.get(f"/api/client/washes/{b_id}", headers=hc).status_code == 404  # запись выключена


def test_book_cancel_and_crm(client, setup):
    a, _, ha, hc = setup
    slots = client.get(f"/api/client/washes/{a['wash']}/slots?day={TOMORROW}", headers=hc).json()
    assert slots[0] == {"time": "09:00", "free": 2}
    r = client.post("/api/client/bookings", json={"wash_id": a["wash"], "day": TOMORROW, "time": "10:00",
                                                 "service_ids": [a["s100"]], "car_number": "4545 ZZ 01"}, headers=hc)
    assert r.status_code == 201
    b = r.json()
    assert b["wash_name"] == "Мойка А" and b["estimate"] == 100 and b["can_change"]
    # Мойка видит запись и клиента в CRM (имя, телефон и согласие из кабинета)
    admin_view = client.get(f"/api/bookings?day={TOMORROW}", headers=ha).json()
    assert admin_view[0]["customer_name"] == "Сино"
    crm = client.get("/api/customers?q=Сино", headers=ha).json()[0]
    assert crm["phone"] == "+992901112233" and crm["marketing_consent"] is True
    # Перенос и отмена — только своих записей
    moved = client.post(f"/api/client/bookings/{b['id']}/move", json={"day": TOMORROW, "time": "11:00"}, headers=hc)
    assert moved.json()["starts_at"].endswith("11:00:00")
    other = client.post("/api/client/register", json={"name": "Чужой", "phone": "+992 90 999 88 77",
                                                      "password": "client123"}).json()["access_token"]
    ho = {"Authorization": f"Bearer {other}"}
    assert client.post(f"/api/client/bookings/{b['id']}/cancel", headers=ho).status_code == 404
    assert client.get("/api/client/bookings", headers=ho).json() == []
    assert client.post(f"/api/client/bookings/{b['id']}/cancel", headers=hc).json()["status"] == "cancelled"
    assert client.get("/api/client/bookings", headers=hc).json()[0]["status_label"] == "Отменена"


def test_my_orders_across_washes(client, setup):
    a, _, ha, hc = setup
    client.post("/api/shifts/open", headers=ha)
    client.post("/api/orders", json={"items": [{"service_id": a["s50"], "washer_id": a["w1"]}],
                                     "car_number": "4545 ZZ 01", "phone": "+992901112233",
                                     "customer_name": "Сино"}, headers=ha)
    orders = client.get("/api/client/orders", headers=hc).json()
    assert len(orders) == 1 and orders[0]["wash_name"] == "Мойка А" and orders[0]["balance"] == 50
    status = client.get(f"/api/public/orders/{orders[0]['public_token']}").json()
    assert status["status_label"] == "Ожидает"
