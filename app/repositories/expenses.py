from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Expense


def list_expenses(db: Session, wash_id: int, limit: int = 100) -> list[Expense]:
    stmt = (
        select(Expense)
        .where(Expense.wash_id == wash_id)
        .order_by(Expense.created_at.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt))


def get_expense(db: Session, wash_id: int, expense_id: int) -> Expense | None:
    return db.scalar(select(Expense).where(Expense.id == expense_id, Expense.wash_id == wash_id))


def create_expense(db: Session, wash_id: int, title: str, amount: int, from_cash: bool = True) -> Expense:
    expense = Expense(wash_id=wash_id, title=title, amount=amount, from_cash=from_cash)
    db.add(expense)
    db.commit()
    db.refresh(expense)
    return expense


def delete_expense(db: Session, expense: Expense) -> None:
    db.delete(expense)
    db.commit()
