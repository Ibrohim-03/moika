"""Касса: сколько наличных должно быть, сверка при закрытии смены, долги клиентов, инкассация."""
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core import clock
from app.models import Collection, Record, Shift, User
from app.repositories import cash as cash_repo
from app.repositories import records as records_repo
from app.repositories import reports as reports_repo
from app.repositories import shifts as shifts_repo
from app.schemas.cash import CashSummary, CollectionIn
from app.services import audit


def cash_summary(db: Session, wash_id: int, shift: Shift) -> CashSummary:
    """Считает кассу смены. Деньги — только из таблицы оплат (возвраты там с минусом).
    Должно быть = утренний остаток + наличные за заказы смены + наличные за старые долги
                  − авансы − расходы из кассы − инкассация"""
    end = shift.closed_at or clock.now() + timedelta(minutes=1)
    methods = reports_repo.payments_by_method(db, wash_id, None, None, shift.id)
    cash_own, repaid = reports_repo.cash_by_origin(db, shift.id)
    # Авансы и расходы не привязаны к смене — берём по времени смены (как в отчётах)
    advances = sum(reports_repo.advances_by_washer(db, wash_id, shift.opened_at, end).values())
    expenses = reports_repo.expenses_sum(db, wash_id, shift.opened_at, end, only_cash=True)
    collections = cash_repo.collections_sum(db, shift.id)
    sales = {"cash": cash_own, "transfer": methods.get("transfer", 0), "qr": methods.get("qr", 0),
             "debt": reports_repo.outstanding(db, wash_id, None, None, shift.id)}

    expected = shift.opening_cash + cash_own + repaid - advances - expenses - collections
    if shift.closed_at is not None and shift.cash_expected is not None:
        # Смена закрыта — показываем расчёт на момент сверки (его уже нельзя «подвинуть»)
        expected = shift.cash_expected

    actual = shift.cash_actual
    return CashSummary(
        shift_id=shift.id,
        opening_cash=shift.opening_cash,
        cash_sales=sales.get("cash", 0),
        debts_repaid=repaid,
        advances=advances,
        expenses=expenses,
        collections=collections,
        expected=expected,
        actual=actual,
        diff=None if actual is None else actual - expected,
        transfer_sales=sales["transfer"],
        qr_sales=sales["qr"],
        debt_sales=sales["debt"],
    )


def current_cash(db: Session, admin: User) -> CashSummary | None:
    """Касса открытой смены (None — смена не открыта)."""
    shift = shifts_repo.get_open_shift(db, admin.wash_id)
    return cash_summary(db, admin.wash_id, shift) if shift else None


def opening_cash_for_new_shift(db: Session, wash_id: int) -> int:
    """Утром в кассе лежит то, что насчитали вчера вечером."""
    last = shifts_repo.get_last_closed_shift(db, wash_id)
    if last is None:
        return 0
    if last.cash_actual is not None:
        return last.cash_actual
    return max(last.cash_expected or 0, 0)


# ---------- Инкассация ----------

def list_collections(db: Session, admin: User) -> list[Collection]:
    return cash_repo.list_collections(db, admin.wash_id)


def add_collection(db: Session, admin: User, data: CollectionIn) -> Collection:
    shift = shifts_repo.get_open_shift(db, admin.wash_id)
    if shift is None:
        raise HTTPException(400, "Инкассация возможна только в открытую смену")
    audit.log(db, admin, "collection_added", data.note, data.amount, shift_id=shift.id)
    return cash_repo.create_collection(db, admin.wash_id, shift.id, admin.id, data.amount, data.note)


def delete_collection(db: Session, admin: User, collection_id: int) -> None:
    collection = cash_repo.get_collection(db, admin.wash_id, collection_id)
    if collection is None:
        raise HTTPException(404, "Инкассация не найдена")
    shift = shifts_repo.get_shift(db, admin.wash_id, collection.shift_id)
    if shift.closed_at is not None:
        raise HTTPException(400, "Смена закрыта — касса уже сверена, удалять нельзя")
    audit.log(db, admin, "collection_deleted", collection.note, collection.amount, shift_id=shift.id)
    cash_repo.delete_collection(db, collection)


# ---------- Долги клиентов ----------
# Долг — это заказ, оплаченный не полностью. Логика — в app/services/orders.py

def list_debts(db: Session, admin: User) -> list[dict]:
    from app.services import orders as orders_service
    return orders_service.list_debts(db, admin)


def pay_debt(db: Session, admin: User, order_id: int, method: str) -> dict:
    """Клиент вернул долг целиком. Наличные попадают в кассу открытой смены."""
    from app.schemas.orders import PaymentIn
    from app.services import orders as orders_service
    order = orders_service._load(db, admin.wash_id, order_id)
    if order.balance <= 0:
        raise HTTPException(400, "Долг уже оплачен")
    order = orders_service.add_payment(db, admin, order_id, PaymentIn(method=method, amount=order.balance))
    return orders_service.to_out(order)
