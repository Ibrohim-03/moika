from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class CashSummary(BaseModel):
    """Касса за смену: сколько наличных должно быть и сколько есть на самом деле.
    expected = opening_cash + cash_sales + debts_repaid − advances − expenses − collections"""
    shift_id: int
    opening_cash: int     # было в кассе утром
    cash_sales: int       # машины, оплаченные наличными
    debts_repaid: int     # долги, которые вернули наличными в эту смену
    advances: int         # авансы мойщикам (выдаются из кассы)
    expenses: int         # расходы, оплаченные из кассы
    collections: int      # инкассация — владелец забрал
    expected: int         # должно быть в кассе
    actual: int | None    # насчитал админ при закрытии (None — смена ещё открыта)
    diff: int | None      # actual − expected: минус — недостача, плюс — излишек
    transfer_sales: int   # для информации: оплачено переводом
    qr_sales: int = 0     # для информации: оплачено по QR
    debt_sales: int       # для информации: ещё не оплачено по заказам смены


class CollectionIn(BaseModel):
    amount: int = Field(gt=0, le=100000000)
    note: str = Field(default="", max_length=200)


class CollectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    shift_id: int
    amount: int
    note: str
    created_by_name: str
    created_at: datetime


class DebtPayIn(BaseModel):
    """Как клиент вернул долг."""
    method: Literal["cash", "transfer", "qr"]
