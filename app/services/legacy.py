"""Перенос старых данных в новую схему (выполняется сам при запуске, повторно ничего не делает).

До появления заказов каждая машина была одной записью Record со способом оплаты в поле payment.
Теперь деньги живут в таблице payments, а записи собраны в заказы. Переносим так,
чтобы касса старых смен посчиталась ровно так же, как раньше."""
import logging

from sqlalchemy import func, select

from app.db.database import SessionLocal
from app.models import Order, Payment, Record
from app.services.customers import find_or_create_vehicle
from app.services.orders import new_token

log = logging.getLogger("moika.legacy")


def migrate_records_to_orders() -> int:
    with SessionLocal() as db:
        legacy = db.scalars(select(Record).where(Record.order_id.is_(None))
                            .order_by(Record.wash_id, Record.created_at, Record.id)).all()
        if not legacy:
            return 0
        numbers: dict[int, int] = {}
        for r in legacy:
            if r.wash_id not in numbers:
                numbers[r.wash_id] = db.scalar(select(func.max(Order.number)).where(Order.wash_id == r.wash_id)) or 1000
            numbers[r.wash_id] += 1
            vehicle = find_or_create_vehicle(db, r.wash_id, r.car_number) if r.car_number else None
            order = Order(wash_id=r.wash_id, number=numbers[r.wash_id], shift_id=r.shift_id,
                          vehicle_id=vehicle.id if vehicle else None, customer_id=vehicle.customer_id if vehicle else None,
                          car_number=r.car_number, status="done", public_token=new_token(),
                          created_at=r.created_at, updated_at=r.created_at)
            db.add(order)
            db.flush()
            r.order_id, r.list_price = order.id, r.price
            if r.payment in ("cash", "transfer"):
                db.add(Payment(wash_id=r.wash_id, order_id=order.id, shift_id=r.shift_id, method=r.payment,
                               amount=r.price, created_at=r.created_at))
            elif r.payment == "debt" and r.paid_at is not None:
                # Долг вернули позже — деньги пришли в кассу той смены, где его закрыли
                db.add(Payment(wash_id=r.wash_id, order_id=order.id, shift_id=r.paid_shift_id,
                               method=r.paid_method or "cash", amount=r.price, created_at=r.paid_at))
        db.commit()
        log.info("Старые записи перенесены в заказы: %s", len(legacy))
        return len(legacy)
