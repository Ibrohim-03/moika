from datetime import datetime

from pydantic import BaseModel

from app.schemas.cash import CashSummary
from app.schemas.records import RecordOut


class WasherRow(BaseModel):
    """Строка таблицы «кому сколько»."""
    washer_id: int
    full_name: str
    percent: int
    cars: int
    total: int            # сколько денег принёс
    washer_share: float   # его доля (60%)
    admin_share: float    # доля админа (40%)
    advances: int         # сколько взял авансом
    to_pay: float         # к выплате = доля - авансы


class ServiceRow(BaseModel):
    name: str
    kind: str
    cars: int
    total: int


class DayRow(BaseModel):
    day: str
    cars: int
    total: int


class Totals(BaseModel):
    cars: int
    total: int
    washer_share: float
    admin_share: float
    advances: int
    expenses: int
    profit: float  # доля админа минус расходы
    # Как платили клиенты
    paid_cash: int       # фактически получено наличными (минус возвраты)
    paid_transfer: int
    paid_qr: int = 0
    paid_debt: int       # ещё должны клиенты по заказам периода


class ReportOut(BaseModel):
    period: str
    date_from: datetime
    date_to: datetime
    washers: list[WasherRow]
    services: list[ServiceRow]
    days: list[DayRow]
    totals: Totals
    cash: CashSummary | None = None  # касса — только в отчёте за смену


class MyPeriod(BaseModel):
    cars: int
    total: int
    earned: float


class MyStats(BaseModel):
    """Что видит мойщик: только свои машины и деньги."""
    full_name: str
    percent: int
    shift_open: bool
    today: MyPeriod
    month: MyPeriod
    month_advances: int
    month_to_pay: float
    records: list[RecordOut]  # машины за сегодня
