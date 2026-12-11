"""Деньги: доли, авансы, прибыль, касса, долги, защита закрытых смен."""
import pytest
from conftest import add_car, close_shift, login, make_wash
from sqlalchemy.exc import IntegrityError

from app.db.database import SessionLocal
from app.models import Shift


@pytest.fixture
def setup(client):
    w = make_wash()
    h = login(client, w["admin"])
    assert client.post("/api/shifts/open", headers=h).status_code == 201
    return w, h


def test_shares_advances_profit(client, setup):
    w, h = setup
    add_car(client, h, w["w1"], w["s50"])     # 50 × 60% = 30 мойщику, 20 админу
    add_car(client, h, w["w2"], w["s100"])    # 100 × 50% = 50 мойщику, 50 админу
    client.post("/api/advances", json={"washer_id": w["w1"], "amount": 10}, headers=h)
    client.post("/api/expenses", json={"title": "Химия", "amount": 15}, headers=h)
    rep = client.get("/api/reports?period=shift", headers=h).json()
    rows = {r["washer_id"]: r for r in rep["washers"]}
    assert rows[w["w1"]]["washer_share"] == 30 and rows[w["w1"]]["to_pay"] == 20
    assert rows[w["w2"]]["washer_share"] == 50 and rows[w["w2"]]["to_pay"] == 50
    t = rep["totals"]
    assert (t["total"], t["washer_share"], t["admin_share"], t["advances"]) == (150, 80, 70, 10)
    assert t["profit"] == 70 - 15


def test_price_and_percent_changes_do_not_touch_old_records(client, setup):
    w, h = setup
    rec = add_car(client, h, w["w1"], w["s50"])
    client.patch(f"/api/prices/{w['s50']}", json={"price": 80}, headers=h)
    client.patch(f"/api/washers/{w['w1']}", json={"percent": 40}, headers=h)
    old = client.get("/api/records", headers=h).json()[0]
    assert old["id"] == rec["id"] and old["price"] == 50 and old["percent"] == 60
    new = add_car(client, h, w["w1"], w["s50"])
    assert new["price"] == 80 and new["percent"] == 40


def test_cash_reconciliation_and_carry_over(client, setup):
    w, h = setup
    add_car(client, h, w["w1"], w["s100"])                                    # +100 наличными
    add_car(client, h, w["w1"], w["s50"], payment="transfer")                 # не в кассе
    debt = add_car(client, h, w["w1"], w["s50"], payment="debt", car_number="1234 ab 01")
    client.post("/api/advances", json={"washer_id": w["w1"], "amount": 20}, headers=h)          # −20
    client.post("/api/expenses", json={"title": "Химия", "amount": 5}, headers=h)               # −5
    client.post("/api/expenses", json={"title": "Свет", "amount": 7, "from_cash": False}, headers=h)
    client.post("/api/cash/collections", json={"amount": 30}, headers=h)                         # −30
    cash = client.get("/api/cash", headers=h).json()
    assert cash["expected"] == 100 - 20 - 5 - 30 == 45
    assert (cash["transfer_sales"], cash["debt_sales"]) == (50, 50)

    assert debt["unpaid"] == 50 and debt["car_number"] == "1234 AB 01"
    paid = client.post(f"/api/cash/debts/{debt['order_id']}/pay", json={"method": "cash"}, headers=h).json()
    assert paid["balance"] == 0 and paid["payments"][0]["method"] == "cash"
    assert client.get("/api/cash", headers=h).json()["expected"] == 95
    assert client.post(f"/api/cash/debts/{debt['order_id']}/pay", json={"method": "cash"}, headers=h).status_code == 400

    rep = close_shift(client, h, cash_actual=90)
    assert rep["cash"]["diff"] == -5  # недостача 5
    nxt = client.post("/api/shifts/open", headers=h).json()
    assert nxt["opening_cash"] == 90  # утром в кассе — то, что насчитали вечером


def test_debt_requires_car_number(client, setup):
    w, h = setup
    r = client.post("/api/records", json={"washer_id": w["w1"], "service_id": w["s50"], "payment": "debt"}, headers=h)
    assert r.status_code == 400


def test_closed_shift_is_locked(client, setup):
    w, h = setup
    rec = add_car(client, h, w["w1"], w["s50"])
    adv = client.post("/api/advances", json={"washer_id": w["w1"], "amount": 10}, headers=h).json()
    exp = client.post("/api/expenses", json={"title": "Химия", "amount": 15}, headers=h).json()
    col = client.post("/api/cash/collections", json={"amount": 5}, headers=h).json()
    close_shift(client, h)
    client.post("/api/shifts/open", headers=h)

    assert client.delete(f"/api/records/{rec['id']}", headers=h).status_code == 400
    assert client.delete(f"/api/advances/{adv['id']}", headers=h).status_code == 400
    assert client.delete(f"/api/expenses/{exp['id']}", headers=h).status_code == 400
    assert client.delete(f"/api/cash/collections/{col['id']}", headers=h).status_code == 400

    # Исправление — запись с минусом и причиной
    r = client.post("/api/advances", json={"washer_id": w["w1"], "amount": -10}, headers=h)
    assert r.status_code == 422  # без причины нельзя
    r = client.post("/api/advances", json={"washer_id": w["w1"], "amount": -10, "note": "вернул аванс"}, headers=h)
    assert r.status_code == 201
    assert client.post("/api/expenses", json={"title": "Химия", "amount": 0}, headers=h).status_code == 422


def test_open_shift_items_can_be_deleted(client, setup):
    w, h = setup
    adv = client.post("/api/advances", json={"washer_id": w["w1"], "amount": 10}, headers=h).json()
    assert client.delete(f"/api/advances/{adv['id']}", headers=h).status_code == 204


def test_only_one_open_shift(client, setup):
    w, h = setup
    assert client.post("/api/shifts/open", headers=h).status_code == 400
    # Даже в обход сайта база не даст вторую открытую смену
    with SessionLocal() as db, pytest.raises(IntegrityError):
        db.add(Shift(wash_id=w["wash"]))
        db.commit()


def test_double_submit_creates_one_car(client, setup):
    w, h = setup
    body = {"washer_id": w["w1"], "service_id": w["s50"]}
    key = {**h, "Idempotency-Key": "c0ffee-123"}
    r1 = client.post("/api/records", json=body, headers=key)
    r2 = client.post("/api/records", json=body, headers=key)
    assert r1.json()["id"] == r2.json()["id"]
    assert len(client.get("/api/records", headers=h).json()) == 1
    add_car(client, h, w["w1"], w["s50"])  # без ключа — обычная новая запись
    assert len(client.get("/api/records", headers=h).json()) == 2


def test_audit_log(client, setup):
    w, h = setup
    rec = add_car(client, h, w["w1"], w["s100"])
    client.delete(f"/api/records/{rec['id']}", headers=h)
    client.patch(f"/api/washers/{w['w1']}", json={"percent": 55}, headers=h)
    client.patch(f"/api/prices/{w['s50']}", json={"price": 60}, headers=h)
    events = {e["kind"]: e for e in client.get("/api/audit", headers=h).json()}
    assert events["record_deleted"]["amount"] == 100 and events["record_deleted"]["label"] == "Удалена машина"
    assert "процент 60 → 55" in events["washer_changed"]["details"]
    assert "цена 50 → 60" in events["service_changed"]["details"]
    assert events["shift_opened"]["user_name"].startswith("Админ")
