"""Экран «Смена»: быстрая запись машины «в 2 клика».

Под капотом каждая быстрая запись — это заказ из одной услуги (см. app/services/orders.py):
так касса, долги, клиенты и отчёты работают одинаково для быстрых и подробных заказов."""
from sqlalchemy.orm import Session

from app.models import Record, User
from app.repositories import records as records_repo
from app.repositories import shifts as shifts_repo
from app.schemas.records import RecordIn
from app.services import orders as orders_service


def list_records(db: Session, admin: User, shift_id: int | None) -> list[Record]:
    """Машины за смену. Без shift_id — за текущую открытую смену."""
    if shift_id is None:
        shift = shifts_repo.get_open_shift(db, admin.wash_id)
        if shift is None:
            return []
        shift_id = shift.id
    return records_repo.list_by_shift(db, admin.wash_id, shift_id)


def add_record(db: Session, admin: User, data: RecordIn, client_key: str | None = None) -> Record:
    """Записать машину: выбрали мойщика и услугу — цена подставляется сама.
    client_key — случайный ключ от браузера: повторная отправка не создаст вторую машину."""
    return orders_service.quick_order(db, admin, data.washer_id, data.service_id, data.car_number,
                                      data.payment, client_key)


def delete_record(db: Session, admin: User, record_id: int) -> None:
    """Удалить машину = отменить её заказ с возвратом денег; в журнале остаётся след."""
    orders_service.delete_quick_record(db, admin, record_id)
