from fastapi import APIRouter

from app.auth.dependencies import DB, AdminUser
from app.schemas.expenses import ExpenseIn, ExpenseOut
from app.services import expenses as expenses_service

router = APIRouter(prefix="/expenses", tags=["Расходы"])


@router.get("", response_model=list[ExpenseOut])
def list_expenses(admin: AdminUser, db: DB):
    return expenses_service.list_expenses(db, admin)


@router.post("", response_model=ExpenseOut, status_code=201)
def add_expense(data: ExpenseIn, admin: AdminUser, db: DB):
    return expenses_service.add_expense(db, admin, data)


@router.delete("/{expense_id}", status_code=204)
def delete_expense(expense_id: int, admin: AdminUser, db: DB):
    expenses_service.delete_expense(db, admin, expense_id)
