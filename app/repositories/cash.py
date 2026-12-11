"""Касса: долги клиентов и инкассация."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models import Collection, Record


def debts_repaid_cash(db: Session, shift_id: int) -> int:
    """Сколько долгов вернули наличными в эту смену."""
    stmt = select(func.coalesce(func.sum(Record.price), 0)).where(
        Record.paid_shift_id == shift_id, Record.paid_method == "cash"
    )
    return db.scalar(stmt)


def list_debts(db: Session, wash_id: int) -> list[Record]:
    """Неоплаченные долги — старые сверху."""
    stmt = (
        select(Record)
        .options(joinedload(Record.washer))
        .where(Record.wash_id == wash_id, Record.payment == "debt", Record.paid_at.is_(None))
        .order_by(Record.created_at)
    )
    return list(db.scalars(stmt))


def collections_sum(db: Session, shift_id: int) -> int:
    stmt = select(func.coalesce(func.sum(Collection.amount), 0)).where(Collection.shift_id == shift_id)
    return db.scalar(stmt)


def list_collections(db: Session, wash_id: int, limit: int = 100) -> list[Collection]:
    stmt = (
        select(Collection)
        .options(joinedload(Collection.created_by))
        .where(Collection.wash_id == wash_id)
        .order_by(Collection.created_at.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt))


def get_collection(db: Session, wash_id: int, collection_id: int) -> Collection | None:
    return db.scalar(select(Collection).where(Collection.id == collection_id, Collection.wash_id == wash_id))


def create_collection(db: Session, wash_id: int, shift_id: int, user_id: int, amount: int, note: str) -> Collection:
    collection = Collection(wash_id=wash_id, shift_id=shift_id, created_by_id=user_id, amount=amount, note=note)
    db.add(collection)
    db.commit()
    db.refresh(collection)
    return collection


def delete_collection(db: Session, collection: Collection) -> None:
    db.delete(collection)
    db.commit()


def save(db: Session, obj):
    db.commit()
    db.refresh(obj)
    return obj
