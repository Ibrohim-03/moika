from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User


def list_washers(db: Session, wash_id: int) -> list[User]:
    stmt = (
        select(User)
        .where(User.wash_id == wash_id, User.role == "washer")
        .order_by(User.is_active.desc(), User.full_name)
    )
    return list(db.scalars(stmt))


def get_washer(db: Session, wash_id: int, washer_id: int) -> User | None:
    return db.scalar(
        select(User).where(User.id == washer_id, User.wash_id == wash_id, User.role == "washer")
    )


def create_washer(db: Session, wash_id: int, data: dict) -> User:
    washer = User(wash_id=wash_id, role="washer", **data)
    db.add(washer)
    db.commit()
    db.refresh(washer)
    return washer


def save(db: Session, washer: User) -> User:
    db.commit()
    db.refresh(washer)
    return washer
