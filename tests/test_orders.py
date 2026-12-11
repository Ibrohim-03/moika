"""Заказы: несколько услуг и мойщиков, скидка, частичная и смешанная оплата, возвраты, отмена, очередь."""
import pytest
from conftest import close_shift, login, make_wash


@pytest.fixture
def ctx(client):
    w = make_wash()
    h = login(client, w["admin"])
    client.post("/api/shifts/open", headers=h)
    return w, h


def order(client, h, w, **extra):
    body = {"items": [{"service_id": w["s100"], "washer_id": w["w1"]},
                      {"service_id": w["s50"], "washer_id": w["w2"]}],
            "car_number": "1234 ab 01", **extra}
    r = client.post("/api/orders", json=body, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def test_order_with_two_workers_and_discount(client, ctx):
    w, h = ctx
    o = order(client, h, w, discount=30, comment="Toyota Camry")
    # Скидка 30 делится пропорционально: 100 → 80, 50 → 40
    assert [i["price"] for i in o["items"]] == [80, 40] and o["total"] == 120
    assert [i["list_price"] for i in o["items"]] == [100, 50]
    assert o["number"] == 1001 and o["status"] == "waiting" and o["payment_status"] == "unpaid"
    rep = client.get("/api/reports?period=shift", headers=h).json()
    rows = {r["washer_id"]: r for r in rep["washers"]}
    assert rows[w["w1"]]["washer_share"] == 48 and rows[w["w2"]]["washer_share"] == 20  # 80×60%, 40×50%
    assert rep["totals"]["total"] == 120 and rep["totals"]["paid_debt"] == 120


def test_partial_and_combined_payment(client, ctx):
    w, h = ctx
    o = order(client, h, w, payments=[{"method": "cash", "amount": 100}])
    assert o["payment_status"] == "partial" and o["balance"] == 50
    assert client.post(f"/api/orders/{o['id']}/payments", json={"method": "qr", "amount": 60},
                       headers=h).status_code == 400  # больше долга нельзя
    o = client.post(f"/api/orders/{o['id']}/payments", json={"method": "qr", "amount": 50}, headers=h).json()
    assert o["payment_status"] == "paid" and o["balance"] == 0
    cash = client.get("/api/cash", headers=h).json()
    assert cash["cash_sales"] == 100 and cash["qr_sales"] == 50 and cash["expected"] == 100
    t = client.get("/api/reports?period=shift", headers=h).json()["totals"]
    assert (t["paid_cash"], t["paid_qr"], t["paid_debt"]) == (100, 50, 0)


def test_refund_and_cancel_return_money(client, ctx):
    w, h = ctx
    o = order(client, h, w, payments=[{"method": "cash", "amount": 150}])
    r = client.post(f"/api/orders/{o['id']}/refunds", json={"method": "cash", "amount": 200, "reason": "ошибка"},
                    headers=h)
    assert r.status_code == 400  # вернуть больше оплаченного нельзя
    o = client.post(f"/api/orders/{o['id']}/refunds", json={"method": "cash", "amount": 20, "reason": "плохо помыли"},
                    headers=h).json()
    assert o["paid"] == 130 and client.get("/api/cash", headers=h).json()["expected"] == 130
    assert client.post(f"/api/orders/{o['id']}/cancel", json={"reason": ""}, headers=h).status_code == 422
    o = client.post(f"/api/orders/{o['id']}/cancel", json={"reason": "клиент уехал"}, headers=h).json()
    assert o["status"] == "cancelled" and o["paid"] == 0 and o["total"] == 0
    assert client.get("/api/cash", headers=h).json()["expected"] == 0
    assert client.get("/api/reports?period=shift", headers=h).json()["totals"]["cars"] == 0
    kinds = {e["kind"] for e in client.get("/api/audit", headers=h).json()}
    assert {"order_cancelled", "order_refund"} <= kinds


def test_queue_statuses_and_history(client, ctx):
    w, h = ctx
    o = order(client, h, w)
    for status in ["accepted", "in_progress", "quality_check", "ready", "done"]:
        o = client.post(f"/api/orders/{o['id']}/status", json={"status": status}, headers=h).json()
        assert o["status"] == status
    detail = client.get(f"/api/orders/{o['id']}", headers=h).json()
    assert [e["status"] for e in detail["events"]] == ["waiting", "accepted", "in_progress", "quality_check",
                                                      "ready", "done"]
    assert client.get("/api/orders", headers=h).json() == []  # выдан — в очереди не висит
    assert client.post(f"/api/orders/{o['id']}/status", json={"status": "cancelled"}, headers=h).status_code == 422


def test_extra_item_and_remove(client, ctx):
    w, h = ctx
    o = order(client, h, w)
    o = client.post(f"/api/orders/{o['id']}/items", json={"service_id": w["s50"], "washer_id": w["w1"]},
                    headers=h).json()
    assert o["total"] == 200 and len(o["items"]) == 3
    o = client.delete(f"/api/orders/{o['id']}/items/{o['items'][2]['id']}", headers=h).json()
    assert o["total"] == 150


def test_closed_shift_order_locked_but_debt_payable(client, ctx):
    w, h = ctx
    o = order(client, h, w)
    close_shift(client, h)
    client.post("/api/shifts/open", headers=h)
    assert client.post(f"/api/orders/{o['id']}/cancel", json={"reason": "поздно"}, headers=h).status_code == 400
    assert client.post(f"/api/orders/{o['id']}/status", json={"status": "done"}, headers=h).status_code == 400
    debts = client.get("/api/cash/debts", headers=h).json()
    assert [d["id"] for d in debts] == [o["id"]]
    client.post(f"/api/cash/debts/{o['id']}/pay", json={"method": "cash"}, headers=h)
    cash = client.get("/api/cash", headers=h).json()
    assert cash["debts_repaid"] == 150 and cash["cash_sales"] == 0 and cash["expected"] == 150


def test_quick_record_is_an_order(client, ctx):
    w, h = ctx
    r = client.post("/api/records", json={"washer_id": w["w1"], "service_id": w["s50"], "payment": "qr"}, headers=h)
    rec = r.json()
    assert rec["order_number"] == 1001 and rec["unpaid"] == 0
    assert client.get("/api/cash", headers=h).json()["qr_sales"] == 50
    assert client.delete(f"/api/records/{rec['id']}", headers=h).status_code == 204
    assert client.get("/api/records", headers=h).json() == []
    assert client.get("/api/cash", headers=h).json()["qr_sales"] == 0  # деньги вернули


def test_public_status_link_has_no_personal_data(client, ctx):
    w, h = ctx
    o = order(client, h, w, customer_name="Ахмад", phone="+992 93 000 11 22", payments=[{"method": "cash", "amount": 50}])
    order(client, h, w, car_number="7777 AA 01")  # вторая машина в очереди
    p = client.get(f"/api/public/orders/{o['public_token']}").json()
    assert p["number"] == o["number"] and p["status_label"] == "Ожидает" and p["queue_position"] == 1
    assert p["total"] == 150 and p["paid"] == 50 and p["balance"] == 100
    text = str(p)
    assert "Ахмад" not in text and "000 11 22" not in text and "992" not in text
    assert client.get("/api/public/orders/wrong-token").status_code == 404
    assert client.get(f"/api/public/orders/{o['public_token']}/qr.svg").headers["content-type"].startswith("image/svg")
