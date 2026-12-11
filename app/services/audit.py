"""Журнал действий: кто, когда и что сделал с деньгами и настройками мойки.

Записи из журнала никто не может удалить или изменить — ни через сайт, ни через API.
Запись добавляется в ту же транзакцию, что и само действие: сохранятся вместе или не сохранятся вовсе."""
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core import clock
from app.models import User
from app.repositories import ai as ai_repo
from app.repositories import shifts as shifts_repo

AUDIT_KINDS = {
    "record_deleted": "Удалена машина",
    "advance_added": "Выдан аванс",
    "advance_deleted": "Удалён аванс",
    "expense_added": "Записан расход",
    "expense_deleted": "Удалён расход",
    "collection_added": "Инкассация",
    "collection_deleted": "Удалена инкассация",
    "debt_paid": "Оплачен долг",
    "shift_opened": "Смена открыта",
    "shift_closed": "Смена закрыта",
    "service_added": "Добавлена услуга",
    "service_changed": "Изменена услуга",
    "service_deleted": "Удалена услуга",
    "washer_added": "Добавлен мойщик",
    "washer_changed": "Изменён мойщик",
    "logout_all": "Выход на всех устройствах",
    "order_cancelled": "Отменён заказ",
    "order_refund": "Возврат денег",
    "order_item_removed": "Убрана услуга из заказа",
    "order_discount": "Скидка на заказ",
    "customer_discount": "Изменена скидка клиента",
    "customer_anonymized": "Удалены данные клиента",
    "mcp_call": "Запрос внешнего ИИ (MCP)",
}


def log(db: Session, user: User, kind: str, details: str = "", amount: int = 0, shift_id: int | None = None) -> None:
    """Добавляет событие в сессию. Сохранится при следующем commit — вместе с самим действием."""
    if user.wash_id is None:
        return  # суперадмин — вне моек
    if shift_id is None:
        shift = shifts_repo.get_open_shift(db, user.wash_id)
        shift_id = shift.id if shift else None
    ai_repo.add_event(db, user.wash_id, shift_id, user.id, kind, details, amount)


def list_events(db: Session, admin: User, days: int) -> list[dict]:
    end = clock.now() + timedelta(minutes=1)
    events = ai_repo.list_events(db, admin.wash_id, end - timedelta(days=days), end, limit=300)
    return [{
        "id": e.id, "created_at": e.created_at, "kind": e.kind, "label": AUDIT_KINDS.get(e.kind, e.kind),
        "details": e.details, "amount": e.amount, "user_name": e.user.full_name,
    } for e in events]
