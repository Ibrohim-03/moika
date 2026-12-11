from fastapi import APIRouter

from app.auth.dependencies import DB, AdminUser, CurrentUser
from app.schemas.prices import ServiceIn, ServiceOut, ServiceUpdate
from app.services import prices as prices_service

router = APIRouter(prefix="/prices", tags=["Услуги и цены"])


@router.get("", response_model=list[ServiceOut])
def list_services(user: CurrentUser, db: DB):
    return prices_service.list_services(db, user)


@router.post("", response_model=ServiceOut, status_code=201)
def create_service(data: ServiceIn, admin: AdminUser, db: DB):
    return prices_service.create_service(db, admin, data)


@router.patch("/{service_id}", response_model=ServiceOut)
def update_service(service_id: int, data: ServiceUpdate, admin: AdminUser, db: DB):
    return prices_service.update_service(db, admin, service_id, data)


@router.delete("/{service_id}", status_code=204)
def delete_service(service_id: int, admin: AdminUser, db: DB):
    prices_service.delete_service(db, admin, service_id)
