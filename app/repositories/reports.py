"""Запросы для отчётов: SUM и COUNT с GROUP BY."""
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Advance, Expense, Order, Payment, Record


def _where(stmt, wash_id: int, start: datetime, end: datetime, shift_id: int | None):
    """Общий фильтр: по смене или по датам. Отменённые услуги в отчёты не попадают."""
    stmt = stmt.where(Record.wash_id == wash_id, Record.is_cancelled.is_(False))
    if shift_id is not None:
        return stmt.where(Record.shift_id == shift_id)
    return stmt.where(Record.created_at >= start, Record.created_at < end)


def by_washer(db: Session, wash_id: int, start, end, shift_id=None):
    """washer_id, машин, сумма, сумма(цена × процент)"""
    stmt = select(
        Record.washer_id,
        func.count(Record.id),
        func.sum(Record.price),
        func.sum(Record.price * Record.percent),
    ).group_by(Record.washer_id)
    return db.execute(_where(stmt, wash_id, start, end, shift_id)).all()


def by_service(db: Session, wash_id: int, start, end, shift_id=None):
    stmt = (
        select(
            Record.service_name,
            Record.service_kind,
            func.count(Record.id),
            func.sum(Record.price),
        )
        .group_by(Record.service_name, Record.service_kind)
        .order_by(func.sum(Record.price).desc())
    )
    return db.execute(_where(stmt, wash_id, start, end, shift_id)).all()


def payments_by_method(db: Session, wash_id: int, start, end, shift_id=None) -> dict[str, int]:
    """Фактически полученные деньги (минус возвраты) по способу: {"cash": 900, "transfer": 300, "qr": 50}.
    За смену — деньги, пришедшие в кассу этой смены; за период — по дате оплаты."""
    stmt = select(Payment.method, func.sum(Payment.amount)).where(Payment.wash_id == wash_id).group_by(Payment.method)
    if shift_id is not None:
        stmt = stmt.where(Payment.shift_id == shift_id)
    else:
        stmt = stmt.where(Payment.created_at >= start, Payment.created_at < end)
    return {method: int(total or 0) for method, total in db.execute(stmt).all()}


def cash_by_origin(db: Session, shift_id: int) -> tuple[int, int]:
    """Наличные смены: (за заказы этой смены, за долги из прошлых смен)."""
    rows = db.execute(
        select(Order.shift_id == shift_id, func.sum(Payment.amount))
        .join(Order, Order.id == Payment.order_id)
        .where(Payment.shift_id == shift_id, Payment.method == "cash")
        .group_by(Order.shift_id == shift_id)
    ).all()
    own = sum(int(total or 0) for is_own, total in rows if is_own)
    other = sum(int(total or 0) for is_own, total in rows if not is_own)
    return own, other


def outstanding(db: Session, wash_id: int, start, end, shift_id=None) -> int:
    """Сколько клиенты ещё должны по заказам периода (или смены)."""
    scope = select(Order.id).where(Order.wash_id == wash_id, Order.status != "cancelled")
    if shift_id is not None:
        scope = scope.where(Order.shift_id == shift_id)
    else:
        scope = scope.where(Order.created_at >= start, Order.created_at < end)
    totals = dict(db.execute(
        select(Record.order_id, func.sum(Record.price))
        .where(Record.order_id.in_(scope), Record.is_cancelled.is_(False)).group_by(Record.order_id)).all())
    paid = dict(db.execute(
        select(Payment.order_id, func.sum(Payment.amount))
        .where(Payment.order_id.in_(scope)).group_by(Payment.order_id)).all())
    return sum(max(int(total or 0) - int(paid.get(order_id) or 0), 0) for order_id, total in totals.items())


def by_day(db: Session, wash_id: int, start, end, shift_id=None):
    day = func.date(Record.created_at)
    stmt = select(day, func.count(Record.id), func.sum(Record.price)).group_by(day).order_by(day)
    return db.execute(_where(stmt, wash_id, start, end, shift_id)).all()


def advances_by_washer(db: Session, wash_id: int, start, end) -> dict[int, int]:
    stmt = (
        select(Advance.washer_id, func.sum(Advance.amount))
        .where(Advance.wash_id == wash_id, Advance.created_at >= start, Advance.created_at < end)
        .group_by(Advance.washer_id)
    )
    return {washer_id: amount for washer_id, amount in db.execute(stmt).all()}


def advances_of_washer(db: Session, washer_id: int, start, end) -> int:
    stmt = select(func.coalesce(func.sum(Advance.amount), 0)).where(
        Advance.washer_id == washer_id, Advance.created_at >= start, Advance.created_at < end
    )
    return db.scalar(stmt)


def expenses_sum(db: Session, wash_id: int, start, end, only_cash: bool = False) -> int:
    """Расходы за период. only_cash=True — только оплаченные из кассы."""
    stmt = select(func.coalesce(func.sum(Expense.amount), 0)).where(
        Expense.wash_id == wash_id, Expense.created_at >= start, Expense.created_at < end
    )
    if only_cash:
        stmt = stmt.where(Expense.from_cash)
    return db.scalar(stmt)


def washer_totals(db: Session, washer_id: int, start, end):
    """Машин, сумма, сумма(цена × процент) — для одного мойщика."""
    stmt = select(
        func.count(Record.id),
        func.coalesce(func.sum(Record.price), 0),
        func.coalesce(func.sum(Record.price * Record.percent), 0),
    ).where(Record.washer_id == washer_id, Record.created_at >= start, Record.created_at < end,
            Record.is_cancelled.is_(False))
    return db.execute(stmt).one()
