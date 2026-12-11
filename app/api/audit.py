from datetime import datetime

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.auth.dependencies import DB, AdminUser
from app.services import audit as audit_service

router = APIRouter(prefix="/audit", tags=["Журнал действий"])


class AuditOut(BaseModel):
    id: int
    created_at: datetime
    kind: str
    label: str      # «Удалена машина», «Выдан аванс»…
    details: str
    amount: int
    user_name: str  # кто сделал


@router.get("", response_model=list[AuditOut])
def list_events(admin: AdminUser, db: DB, days: int = Query(default=30, ge=1, le=365)):
    """Журнал действий мойки за последние дни (до 300 событий). Только чтение."""
    return audit_service.list_events(db, admin, days)
