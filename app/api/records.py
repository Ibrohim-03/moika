from typing import Annotated

from fastapi import APIRouter, Header

from app.auth.dependencies import DB, AdminUser
from app.schemas.records import RecordIn, RecordOut
from app.services import records as records_service

router = APIRouter(prefix="/records", tags=["Машины"])


@router.get("", response_model=list[RecordOut])
def list_records(admin: AdminUser, db: DB, shift_id: int | None = None):
    return records_service.list_records(db, admin, shift_id)


@router.post("", response_model=RecordOut, status_code=201)
def add_record(
    data: RecordIn,
    admin: AdminUser,
    db: DB,
    idempotency_key: Annotated[str | None, Header(max_length=64)] = None,
):
    """Записать машину. Заголовок Idempotency-Key защищает от двойной записи при повторной отправке."""
    return records_service.add_record(db, admin, data, idempotency_key)


@router.delete("/{record_id}", status_code=204)
def delete_record(record_id: int, admin: AdminUser, db: DB):
    records_service.delete_record(db, admin, record_id)
