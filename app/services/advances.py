from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Advance, User
from app.repositories import advances as advances_repo
from app.schemas.advances import AdvanceIn
from app.services import audit
from app.services import washers as washers_service
from app.services.history_lock import ensure_in_open_shift


def list_advances(db: Session, admin: User) -> list[Advance]:
    return advances_repo.list_advances(db, admin.wash_id)


def add_advance(db: Session, admin: User, data: AdvanceIn) -> Advance:
    washer = washers_service.get_or_404(db, admin.wash_id, data.washer_id)
    audit.log(db, admin, "advance_added", f"{washer.full_name}{', ' + data.note if data.note else ''}", data.amount)
    return advances_repo.create_advance(db, admin.wash_id, washer.id, data.amount, data.note)


def delete_advance(db: Session, admin: User, advance_id: int) -> None:
    advance = advances_repo.get_advance(db, admin.wash_id, advance_id)
    if advance is None:
        raise HTTPException(404, "Аванс не найден")
    ensure_in_open_shift(db, admin.wash_id, advance.created_at)
    audit.log(db, admin, "advance_deleted", f"{advance.washer_name}{', ' + advance.note if advance.note else ''}",
              advance.amount)
    advances_repo.delete_advance(db, advance)
