from fastapi import APIRouter

from app.auth.dependencies import DB, AdminUser
from app.schemas.washers import WasherCreate, WasherOut, WasherUpdate
from app.services import washers as washers_service

router = APIRouter(prefix="/washers", tags=["Мойщики"])


@router.get("", response_model=list[WasherOut])
def list_washers(admin: AdminUser, db: DB):
    return washers_service.list_washers(db, admin)


@router.post("", response_model=WasherOut, status_code=201)
def create_washer(data: WasherCreate, admin: AdminUser, db: DB):
    return washers_service.create_washer(db, admin, data)


@router.patch("/{washer_id}", response_model=WasherOut)
def update_washer(washer_id: int, data: WasherUpdate, admin: AdminUser, db: DB):
    """Поменять процент, телефон, пароль или отключить мойщика."""
    return washers_service.update_washer(db, admin, washer_id, data)
