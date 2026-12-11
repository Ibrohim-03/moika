"""Данные для ИИ-помощника: журнал удалений, выводы ИИ, поиск машин."""
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models import Advance, AiReview, AuditEvent, Expense, Record, User


# ---------- Журнал действий ----------

def add_event(db: Session, wash_id: int, shift_id: int | None, user_id: int,
              kind: str, details: str, amount: int) -> None:
    """Добавляет событие в сессию. Сохранится вместе с основным действием (один commit)."""
    db.add(AuditEvent(wash_id=wash_id, shift_id=shift_id, user_id=user_id,
                      kind=kind, details=details[:300], amount=amount))


def list_events(db: Session, wash_id: int, start: datetime, end: datetime,
                shift_id: int | None = None, limit: int = 100) -> list[AuditEvent]:
    stmt = select(AuditEvent).options(joinedload(AuditEvent.user)).where(AuditEvent.wash_id == wash_id)
    if shift_id is not None:
        stmt = stmt.where(AuditEvent.shift_id == shift_id)
    else:
        stmt = stmt.where(AuditEvent.created_at >= start, AuditEvent.created_at < end)
    return list(db.scalars(stmt.order_by(AuditEvent.created_at.desc()).limit(limit)))


def count_events(db: Session, wash_id: int, kind: str, start: datetime, end: datetime) -> int:
    stmt = select(func.count(AuditEvent.id)).where(
        AuditEvent.wash_id == wash_id, AuditEvent.kind == kind,
        AuditEvent.created_at >= start, AuditEvent.created_at < end,
    )
    return db.scalar(stmt)


# ---------- Выводы ИИ ----------

def save_review(db: Session, wash_id: int, shift_id: int, risk: str, text: str) -> AiReview:
    review = AiReview(wash_id=wash_id, shift_id=shift_id, risk=risk, text=text)
    db.add(review)
    db.commit()
    db.refresh(review)
    return review


def list_reviews(db: Session, wash_id: int, limit: int = 20) -> list[AiReview]:
    stmt = (
        select(AiReview)
        .where(AiReview.wash_id == wash_id)
        .order_by(AiReview.created_at.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt))


# ---------- Авансы и расходы за период ----------

def list_advances(db: Session, wash_id: int, start: datetime, end: datetime, limit: int = 200) -> list[Advance]:
    stmt = (
        select(Advance)
        .options(joinedload(Advance.washer))
        .where(Advance.wash_id == wash_id, Advance.created_at >= start, Advance.created_at < end)
        .order_by(Advance.created_at.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt))


def list_expenses(db: Session, wash_id: int, start: datetime, end: datetime, limit: int = 200) -> list[Expense]:
    stmt = (
        select(Expense)
        .where(Expense.wash_id == wash_id, Expense.created_at >= start, Expense.created_at < end)
        .order_by(Expense.created_at.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt))


# ---------- Поиск машин ----------

def find_records(db: Session, wash_id: int, start: datetime, end: datetime,
                 car_number: str = "", washer_name: str = "", limit: int = 100) -> list[Record]:
    stmt = (
        select(Record)
        .options(joinedload(Record.washer))
        .where(Record.wash_id == wash_id, Record.created_at >= start, Record.created_at < end,
               Record.is_cancelled.is_(False))
    )
    if car_number:
        # Сравниваем без пробелов: «1234ab01» найдёт «1234 AB 01»
        plain = car_number.replace(" ", "").upper()
        stmt = stmt.where(func.replace(Record.car_number, " ", "").contains(plain))
    if washer_name:
        stmt = stmt.join(User, User.id == Record.washer_id).where(User.full_name.icontains(washer_name))
    return list(db.scalars(stmt.order_by(Record.created_at.desc()).limit(limit)))
