from fastapi import APIRouter

from app.auth.dependencies import DB, AdminUser
from app.schemas.cash import CashSummary, CollectionIn, CollectionOut, DebtPayIn
from app.schemas.orders import OrderOut
from app.services import cash as cash_service

router = APIRouter(prefix="/cash", tags=["Касса"])


@router.get("", response_model=CashSummary | None)
def current_cash(admin: AdminUser, db: DB):
    """Сколько наличных сейчас должно быть в кассе (null — смена не открыта)."""
    return cash_service.current_cash(db, admin)


@router.get("/collections", response_model=list[CollectionOut])
def list_collections(admin: AdminUser, db: DB):
    return cash_service.list_collections(db, admin)


@router.post("/collections", response_model=CollectionOut, status_code=201)
def add_collection(data: CollectionIn, admin: AdminUser, db: DB):
    """Инкассация: владелец забрал наличные из кассы."""
    return cash_service.add_collection(db, admin, data)


@router.delete("/collections/{collection_id}", status_code=204)
def delete_collection(collection_id: int, admin: AdminUser, db: DB):
    cash_service.delete_collection(db, admin, collection_id)


@router.get("/debts", response_model=list[OrderOut])
def list_debts(admin: AdminUser, db: DB):
    """Кто сколько должен: заказы, оплаченные не полностью."""
    return cash_service.list_debts(db, admin)


@router.post("/debts/{order_id}/pay", response_model=OrderOut)
def pay_debt(order_id: int, data: DebtPayIn, admin: AdminUser, db: DB):
    """Клиент вернул весь долг по заказу (наличные, перевод или QR)."""
    return cash_service.pay_debt(db, admin, order_id, data.method)
