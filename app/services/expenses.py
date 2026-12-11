from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Expense, User
from app.repositories import expenses as expenses_repo
from app.schemas.expenses import ExpenseIn
from app.services import audit
from app.services.history_lock import ensure_in_open_shift


def list_expenses(db: Session, admin: User) -> list[Expense]:
    return expenses_repo.list_expenses(db, admin.wash_id)


def add_expense(db: Session, admin: User, data: ExpenseIn) -> Expense:
    where = "из кассы" if data.from_cash else "не из кассы"
    audit.log(db, admin, "expense_added", f"{data.title} ({where})", data.amount)
    return expenses_repo.create_expense(db, admin.wash_id, data.title, data.amount, data.from_cash)


def delete_expense(db: Session, admin: User, expense_id: int) -> None:
    expense = expenses_repo.get_expense(db, admin.wash_id, expense_id)
    if expense is None:
        raise HTTPException(404, "Расход не найден")
    ensure_in_open_shift(db, admin.wash_id, expense.created_at)
    audit.log(db, admin, "expense_deleted", expense.title, expense.amount)
    expenses_repo.delete_expense(db, expense)
