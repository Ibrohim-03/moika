"""Перенос старых записей (до заказов) в заказы с оплатами — касса старых смен не должна измениться."""
from conftest import login, make_wash

from app.core import clock
from app.db.database import SessionLocal
from app.models import Order, Payment, Record, Shift
from app.services.legacy import migrate_records_to_orders


def test_old_records_become_orders_with_same_money(client):
    w = make_wash()
    with SessionLocal() as db:
        s1 = Shift(wash_id=w["wash"], opened_at=clock.now(), closed_at=clock.now(), cash_expected=0, cash_actual=0)
        s2 = Shift(wash_id=w["wash"], opened_at=clock.now())
        db.add_all([s1, s2])
        db.flush()
        old = dict(wash_id=w["wash"], washer_id=w["w1"], service_id=w["s50"], service_name="Легковая",
                   price=50, percent=60)
        db.add_all([
            Record(shift_id=s1.id, payment="cash", car_number="1111 AA 01", **old),
            Record(shift_id=s1.id, payment="transfer", **old),
            Record(shift_id=s1.id, payment="debt", car_number="2222 BB 02", **old),            # не оплачен
            Record(shift_id=s1.id, payment="debt", car_number="3333 CC 03", paid_at=clock.now(),
                   paid_method="cash", paid_shift_id=s2.id, **old),                             # вернули во 2-й смене
        ])
        db.commit()

    assert migrate_records_to_orders() == 4
    assert migrate_records_to_orders() == 0  # второй запуск ничего не делает

    with SessionLocal() as db:
        assert db.query(Order).count() == 4 and db.query(Record).filter(Record.order_id.is_(None)).count() == 0
        pays = {(p.method, p.shift_id) for p in db.query(Payment)}
        assert pays == {("cash", s1.id), ("transfer", s1.id), ("cash", s2.id)}
    h = login(client, w["admin"])
    cash = client.get("/api/cash", headers=h).json()  # открыта смена 2
    assert cash["debts_repaid"] == 50 and cash["cash_sales"] == 0
    debts = client.get("/api/cash/debts", headers=h).json()
    assert [d["car_number"] for d in debts] == ["2222 BB 02"]
