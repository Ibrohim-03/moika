"""Закрытая смена — это финансовый документ: её деньги уже сверены с кассой.

Авансы и расходы не привязаны к смене напрямую, поэтому смотрим на время:
удалять можно только то, что записано во время текущей открытой смены.
Ошибку в закрытой смене исправляют новой записью с минусом — так история остаётся честной."""
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.repositories import shifts as shifts_repo

LOCKED = "Это из закрытой смены — удалять нельзя. Чтобы исправить, добавьте запись с минусом и причиной"


def ensure_in_open_shift(db: Session, wash_id: int, created_at: datetime) -> None:
    shift = shifts_repo.get_open_shift(db, wash_id)
    if shift is None or created_at < shift.opened_at:
        raise HTTPException(400, LOCKED)
