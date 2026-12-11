from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models import Advance


def list_advances(db: Session, wash_id: int, limit: int = 100) -> list[Advance]:
    stmt = (
        select(Advance)
        .options(joinedload(Advance.washer))
        .where(Advance.wash_id == wash_id)
        .order_by(Advance.created_at.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt))


def get_advance(db: Session, wash_id: int, advance_id: int) -> Advance | None:
    return db.scalar(select(Advance).where(Advance.id == advance_id, Advance.wash_id == wash_id))


def create_advance(db: Session, wash_id: int, washer_id: int, amount: int, note: str) -> Advance:
    advance = Advance(wash_id=wash_id, washer_id=washer_id, amount=amount, note=note)
    db.add(advance)
    db.commit()
    db.refresh(advance)
    return advance


def delete_advance(db: Session, advance: Advance) -> None:
    db.delete(advance)
    db.commit()
