from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models import Order, Record


def list_by_shift(db: Session, wash_id: int, shift_id: int) -> list[Record]:
    stmt = (
        select(Record)
        .options(joinedload(Record.washer),
                 selectinload(Record.order).selectinload(Order.items),
                 selectinload(Record.order).selectinload(Order.payments))
        .where(Record.wash_id == wash_id, Record.shift_id == shift_id, Record.is_cancelled.is_(False))
        .order_by(Record.created_at.desc())
    )
    return list(db.scalars(stmt))


def list_by_washer(db: Session, washer_id: int, start: datetime, end: datetime) -> list[Record]:
    stmt = (
        select(Record)
        .options(joinedload(Record.washer))
        .where(Record.washer_id == washer_id, Record.created_at >= start, Record.created_at < end,
               Record.is_cancelled.is_(False))
        .order_by(Record.created_at.desc())
    )
    return list(db.scalars(stmt))


def get_record(db: Session, wash_id: int, record_id: int) -> Record | None:
    return db.scalar(select(Record).where(Record.id == record_id, Record.wash_id == wash_id))


def get_by_client_key(db: Session, wash_id: int, client_key: str) -> Record | None:
    return db.scalar(select(Record).where(Record.wash_id == wash_id, Record.client_key == client_key))


def create_record(db: Session, **data) -> Record:
    record = Record(**data)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def delete_record(db: Session, record: Record) -> None:
    db.delete(record)
    db.commit()
