from fastapi import APIRouter

from app.auth.dependencies import DB, AdminUser
from app.schemas.advances import AdvanceIn, AdvanceOut
from app.services import advances as advances_service

router = APIRouter(prefix="/advances", tags=["Авансы"])


@router.get("", response_model=list[AdvanceOut])
def list_advances(admin: AdminUser, db: DB):
    return advances_service.list_advances(db, admin)


@router.post("", response_model=AdvanceOut, status_code=201)
def add_advance(data: AdvanceIn, admin: AdminUser, db: DB):
    return advances_service.add_advance(db, admin, data)


@router.delete("/{advance_id}", status_code=204)
def delete_advance(advance_id: int, admin: AdminUser, db: DB):
    advances_service.delete_advance(db, admin, advance_id)
