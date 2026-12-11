from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import Record, Shift


def get_open_shift(db: Session, wash_id: int) -> Shift | None:
    return db.scalar(
        select(Shift).where(Shift.wash_id == wash_id, Shift.closed_at.is_(None))
    )


def get_shift(db: Session, wash_id: int, shift_id: int) -> Shift | None:
    return db.scalar(select(Shift).where(Shift.id == shift_id, Shift.wash_id == wash_id))


def get_last_closed_shift(db: Session, wash_id: int) -> Shift | None:
    """Последняя закрытая смена — из неё берём остаток кассы на утро."""
    return db.scalar(
        select(Shift)
        .where(Shift.wash_id == wash_id, Shift.closed_at.is_not(None))
        .order_by(Shift.closed_at.desc())
        .limit(1)
    )


def create_shift(db: Session, wash_id: int, opening_cash: int = 0) -> Shift:
    shift = Shift(wash_id=wash_id, opening_cash=opening_cash)
    db.add(shift)
    db.commit()
    db.refresh(shift)
    return shift


def save(db: Session, shift: Shift) -> Shift:
    db.commit()
    db.refresh(shift)
    return shift


def list_shifts_with_totals(db: Session, wash_id: int, limit: int = 30):
    """Последние смены + сколько машин и денег (LEFT JOIN, GROUP BY).
    Кто закрыл смену — подгружаем отдельным запросом (selectinload), без N+1."""
    stmt = (
        select(
            Shift,
            func.count(Record.id),
            func.coalesce(func.sum(Record.price), 0),
        )
        .outerjoin(Record, (Record.shift_id == Shift.id) & (Record.is_cancelled.is_(False)))
        .options(selectinload(Shift.closed_by))
        .where(Shift.wash_id == wash_id)
        .group_by(Shift.id)
        .order_by(Shift.opened_at.desc())
        .limit(limit)
    )
    return db.execute(stmt).all()
