from fastapi import APIRouter

from app.auth.dependencies import DB, SuperAdmin
from app.schemas.auth import WashOut
from app.schemas.washes import AdminCreate, AdminOut, AdminUpdate, WashCard, WashCreate, WashUpdate
from app.services import washes as washes_service

router = APIRouter(prefix="/washes", tags=["Суперадмин: мойки"])


@router.get("", response_model=list[WashCard])
def list_washes(_: SuperAdmin, db: DB):
    return washes_service.list_washes(db)


@router.post("", response_model=WashOut, status_code=201)
def create_wash(data: WashCreate, _: SuperAdmin, db: DB):
    """Новая мойка + её админ (по этому логину админ потом входит)."""
    return washes_service.create_wash(db, data)


@router.patch("/{wash_id}", response_model=WashOut)
def update_wash(wash_id: int, data: WashUpdate, _: SuperAdmin, db: DB):
    """Переименовать или отключить/включить мойку."""
    return washes_service.update_wash(db, wash_id, data)


@router.post("/{wash_id}/admins", response_model=AdminOut, status_code=201)
def add_admin(wash_id: int, data: AdminCreate, _: SuperAdmin, db: DB):
    return washes_service.add_admin(db, wash_id, data)


@router.patch("/admins/{admin_id}", response_model=AdminOut)
def update_admin(admin_id: int, data: AdminUpdate, _: SuperAdmin, db: DB):
    """Сменить имя, пароль или отключить админа."""
    return washes_service.update_admin(db, admin_id, data)
