from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Service, User
from app.repositories import prices as prices_repo
from app.schemas.prices import ServiceIn, ServiceUpdate
from app.services import audit

FIELD_NAMES = {"name": "название", "price": "цена", "kind": "картинка"}


def list_services(db: Session, user: User) -> list[Service]:
    return prices_repo.list_services(db, user.wash_id)


def get_or_404(db: Session, wash_id: int, service_id: int) -> Service:
    service = prices_repo.get_service(db, wash_id, service_id)
    if service is None or not service.is_active:
        raise HTTPException(404, "Услуга не найдена")
    return service


def create_service(db: Session, admin: User, data: ServiceIn) -> Service:
    audit.log(db, admin, "service_added", data.name, data.price)
    return prices_repo.create_service(db, admin.wash_id, data.name, data.price, data.kind)


def update_service(db: Session, admin: User, service_id: int, data: ServiceUpdate) -> Service:
    service = get_or_404(db, admin.wash_id, service_id)
    changes = data.model_dump(exclude_unset=True)
    diff = [f"{FIELD_NAMES.get(k, k)} {getattr(service, k)} → {v}" for k, v in changes.items() if getattr(service, k) != v]
    for key, value in changes.items():
        setattr(service, key, value)
    if diff:
        audit.log(db, admin, "service_changed", f"{service.name}: {', '.join(diff)}", service.price)
    return prices_repo.save(db, service)


def delete_service(db: Session, admin: User, service_id: int) -> None:
    """Не удаляем из базы (на услугу ссылаются старые записи) — просто скрываем."""
    service = get_or_404(db, admin.wash_id, service_id)
    service.is_active = False
    audit.log(db, admin, "service_deleted", service.name, service.price)
    prices_repo.save(db, service)
