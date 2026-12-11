from typing import Annotated, Literal

from fastapi import APIRouter, Header

from app.auth.dependencies import DB, AdminUser
from app.schemas.orders import (
    CancelIn, OrderDetail, OrderIn, OrderItemIn, OrderOut, PaymentIn, RefundIn, StatusIn,
)
from app.services import orders as orders_service

router = APIRouter(prefix="/orders", tags=["Заказы и очередь"])


@router.get("", response_model=list[OrderOut])
def list_orders(admin: AdminUser, db: DB, scope: Literal["active", "shift"] = "active", shift_id: int | None = None):
    """active — очередь (машины ещё на мойке); shift — все заказы смены."""
    return orders_service.list_orders(db, admin, scope, shift_id)


@router.post("", response_model=OrderOut, status_code=201)
def create_order(data: OrderIn, admin: AdminUser, db: DB,
                 idempotency_key: Annotated[str | None, Header(max_length=64)] = None):
    """Новый заказ: несколько услуг с исполнителями, скидка, оплата (можно частично или позже)."""
    return orders_service.to_out(orders_service.create_order(db, admin, data, idempotency_key))


@router.get("/{order_id}", response_model=OrderDetail)
def get_order(order_id: int, admin: AdminUser, db: DB):
    """Карточка заказа с историей статусов."""
    return orders_service.get_detail(db, admin, order_id)


@router.post("/{order_id}/status", response_model=OrderOut)
def set_status(order_id: int, data: StatusIn, admin: AdminUser, db: DB):
    """Очередь: ожидает → принят → в работе → проверка качества → готов → выдан."""
    return orders_service.to_out(orders_service.set_status(db, admin, order_id, data.status, data.note))


@router.post("/{order_id}/items", response_model=OrderOut)
def add_item(order_id: int, data: OrderItemIn, admin: AdminUser, db: DB):
    """Дополнительная услуга к заказу."""
    return orders_service.to_out(orders_service.add_item(db, admin, order_id, data.service_id, data.washer_id))


@router.delete("/{order_id}/items/{record_id}", response_model=OrderOut)
def remove_item(order_id: int, record_id: int, admin: AdminUser, db: DB):
    return orders_service.to_out(orders_service.remove_item(db, admin, order_id, record_id))


@router.post("/{order_id}/payments", response_model=OrderOut)
def add_payment(order_id: int, data: PaymentIn, admin: AdminUser, db: DB):
    """Оплата: можно частями и разными способами (наличные + QR)."""
    return orders_service.to_out(orders_service.add_payment(db, admin, order_id, data))


@router.post("/{order_id}/refunds", response_model=OrderOut)
def refund(order_id: int, data: RefundIn, admin: AdminUser, db: DB):
    """Возврат денег клиенту с причиной."""
    return orders_service.to_out(orders_service.refund(db, admin, order_id, data))


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel(order_id: int, data: CancelIn, admin: AdminUser, db: DB):
    """Отмена с причиной. Оплаченное автоматически возвращается тем же способом."""
    return orders_service.to_out(orders_service.cancel(db, admin, order_id, data.reason))
