"""Онлайн-запись: свободное время по боксам, нет двойной брони, перенос и отмена, заказ из записи."""
from datetime import timedelta

import pytest
from conftest import login, make_wash
from sqlalchemy.exc import IntegrityError

from app.core import clock
from app.db.database import SessionLocal
from app.models import Booking

TOMORROW = (clock.today() + timedelta(days=1)).isoformat()


@pytest.fixture
def ctx(client):
    w = make_wash()
    h = login(client, w["admin"])
    s = client.patch("/api/wash/settings", json={"boxes": 2, "open_time": "09:00", "close_time": "12:00",
                                                  "slot_minutes": 60, "booking_enabled": True,
                                                  "address": "ул. Рудаки 1"}, headers=h).json()
    return w, h, s["public_token"]


def book(client, token, w, phone, time="10:00", **extra):
    return client.post(f"/api/public/wash/{token}/bookings", json={
        "day": TOMORROW, "time": time, "service_ids": [w["s50"]], "name": "Клиент", "phone": phone,
        "car_number": "", **extra})


def test_public_page_and_slots(client, ctx):
    w, h, token = ctx
    info = client.get(f"/api/public/wash/{token}").json()
    assert info["name"] == "Мойка А" and info["address"] == "ул. Рудаки 1" and len(info["services"]) == 2
    slots = client.get(f"/api/public/wash/{token}/slots?day={TOMORROW}").json()
    assert [s["time"] for s in slots] == ["09:00", "10:00", "11:00"] and all(s["free"] == 2 for s in slots)
    assert client.get("/api/public/wash/wrong/slots?day=" + TOMORROW).status_code == 404
    client.patch("/api/wash/settings", json={"booking_enabled": False}, headers=h)
    assert client.get(f"/api/public/wash/{token}").status_code == 404  # запись выключена


def test_no_double_booking(client, ctx):
    w, h, token = ctx
    assert book(client, token, w, "900000001").status_code == 201
    assert book(client, token, w, "900000002").status_code == 201
    r = book(client, token, w, "900000003")
    assert r.status_code == 409  # два бокса — третья машина на 10:00 не влезает
    assert client.get(f"/api/public/wash/{token}/slots?day={TOMORROW}").json()[1] == {"time": "10:00", "free": 0}
    # Даже в обход сайта база не даст занять тот же бокс в то же время
    first = client.get("/api/bookings?day=" + TOMORROW, headers=h).json()[0]
    with SessionLocal() as db, pytest.raises(IntegrityError):
        db.add(Booking(wash_id=w["wash"], token="x" * 20, starts_at=clock.now().replace(
            year=int(TOMORROW[:4]), month=int(TOMORROW[5:7]), day=int(TOMORROW[8:]), hour=10, minute=0, second=0,
            microsecond=0), slot_no=first["slot_no"], customer_name="Хакер", phone="1"))
        db.commit()


def test_cancel_and_move_by_personal_link(client, ctx):
    w, h, token = ctx
    b = book(client, token, w, "900000001", consent=True).json()
    moved = client.post(f"/api/public/bookings/{b['token']}/move", json={"day": TOMORROW, "time": "11:00"}).json()
    assert moved["starts_at"].endswith("11:00:00")
    assert client.post(f"/api/public/bookings/{b['token']}/move",
                       json={"day": TOMORROW, "time": "10:30"}).status_code == 400  # нет такого слота
    cancelled = client.post(f"/api/public/bookings/{b['token']}/cancel").json()
    assert cancelled["status"] == "cancelled" and cancelled["can_change"] is False
    # Отменённая запись освобождает место
    assert client.get(f"/api/public/wash/{token}/slots?day={TOMORROW}").json()[2]["free"] == 2
    # Клиент с согласием на рассылку попал в CRM
    c = client.get("/api/customers?q=900000001", headers=h).json()[0]
    assert c["marketing_consent"] is True


def test_validation_and_limits(client, ctx):
    w, h, token = ctx
    past = client.post(f"/api/public/wash/{token}/bookings", json={
        "day": (clock.today() - timedelta(days=1)).isoformat(), "time": "10:00", "service_ids": [w["s50"]],
        "name": "Клиент", "phone": "900000001"})
    assert past.status_code == 400
    assert book(client, token, w, "900000001", time="09:00").status_code == 201
    assert book(client, token, w, "900000001", time="10:00").status_code == 201
    assert book(client, token, w, "900000001", time="11:00").status_code == 429  # не больше 2 записей на телефон
    assert book(client, token, w, "12").status_code == 422


def test_booking_becomes_order(client, ctx):
    w, h, token = ctx
    b = book(client, token, w, "900000005", car_number="8888 ZZ 08").json()
    booking = client.get("/api/bookings?day=" + TOMORROW, headers=h).json()[0]
    client.post("/api/shifts/open", headers=h)
    o = client.post("/api/orders", json={"items": [{"service_id": w["s50"], "washer_id": w["w1"]}],
                                         "car_number": booking["car_number"], "booking_id": booking["id"]},
                    headers=h).json()
    assert client.get("/api/bookings?day=" + TOMORROW, headers=h).json()[0]["status"] == "arrived"
    assert o["customer_name"] == "Клиент"  # клиент из записи привязан к заказу по номеру машины
    assert client.get(f"/api/public/bookings/{b['token']}").json()["can_change"] is False
