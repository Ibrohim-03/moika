from typing import Literal

from fastapi import APIRouter

from app.auth.dependencies import DB, AdminUser, CurrentUser
from app.schemas.reports import MyStats, ReportOut
from app.services import reports as reports_service

router = APIRouter(prefix="/reports", tags=["Отчёты"])


@router.get("", response_model=ReportOut)
def get_report(
    admin: AdminUser,
    db: DB,
    period: Literal["day", "week", "month", "shift"] = "day",
    shift_id: int | None = None,
):
    """Отчёт за день / неделю / месяц или за одну смену."""
    return reports_service.get_report(db, admin, period, shift_id)


@router.get("/me", response_model=MyStats)
def my_stats(user: CurrentUser, db: DB):
    """Для мойщика: сколько заработал сегодня и за месяц."""
    return reports_service.my_stats(db, user)
