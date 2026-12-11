from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import CarWash, Record, User


def list_washes(db: Session) -> list[CarWash]:
    return list(db.scalars(select(CarWash).order_by(CarWash.created_at.desc())))


def get_wash(db: Session, wash_id: int) -> CarWash | None:
    return db.get(CarWash, wash_id)


def list_admins(db: Session) -> list[User]:
    return list(db.scalars(select(User).where(User.role == "admin").order_by(User.id)))


def get_admin(db: Session, user_id: int) -> User | None:
    return db.scalar(select(User).where(User.id == user_id, User.role == "admin"))


def washers_count(db: Session) -> dict[int, int]:
    """Сколько работающих мойщиков на каждой мойке."""
    stmt = (
        select(User.wash_id, func.count(User.id))
        .where(User.role == "washer", User.is_active)
        .group_by(User.wash_id)
    )
    return dict(db.execute(stmt).all())


def totals_since(db: Session, start: datetime) -> dict[int, tuple[int, int]]:
    """Машин и выручка по каждой мойке с даты start."""
    stmt = (
        select(Record.wash_id, func.count(Record.id), func.sum(Record.price))
        .where(Record.created_at >= start, Record.is_cancelled.is_(False))
        .group_by(Record.wash_id)
    )
    return {wash_id: (cars, total) for wash_id, cars, total in db.execute(stmt).all()}


def create_wash_with_admin(
    db: Session, wash_name: str, full_name: str, username: str, hashed_password: str
) -> CarWash:
    wash = CarWash(name=wash_name)
    db.add(wash)
    db.flush()  # чтобы у мойки появился id
    db.add(User(
        wash_id=wash.id, username=username, hashed_password=hashed_password,
        full_name=full_name, role="admin", percent=0,
    ))
    db.commit()
    db.refresh(wash)
    return wash


def create_admin(db: Session, wash_id: int, full_name: str, username: str, hashed_password: str) -> User:
    admin = User(
        wash_id=wash_id, username=username, hashed_password=hashed_password,
        full_name=full_name, role="admin", percent=0,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    return admin


def save(db: Session, obj):
    db.commit()
    db.refresh(obj)
    return obj
