from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Service


def list_services(db: Session, wash_id: int) -> list[Service]:
    stmt = (
        select(Service)
        .where(Service.wash_id == wash_id, Service.is_active)
        .order_by(Service.price)
    )
    return list(db.scalars(stmt))


def get_service(db: Session, wash_id: int, service_id: int) -> Service | None:
    return db.scalar(
        select(Service).where(Service.id == service_id, Service.wash_id == wash_id)
    )


def create_service(db: Session, wash_id: int, name: str, price: int, kind: str) -> Service:
    service = Service(wash_id=wash_id, name=name, price=price, kind=kind)
    db.add(service)
    db.commit()
    db.refresh(service)
    return service


def save(db: Session, service: Service) -> Service:
    db.commit()
    db.refresh(service)
    return service
