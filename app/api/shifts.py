from fastapi import APIRouter, BackgroundTasks

from app.auth.dependencies import DB, AdminUser, CurrentUser
from app.schemas.reports import ReportOut
from app.schemas.shifts import CloseShiftIn, ShiftListItem, ShiftOut
from app.services import ai as ai_service
from app.services import shifts as shifts_service

router = APIRouter(prefix="/shifts", tags=["Смены"])


@router.get("/current", response_model=ShiftOut | None)
def current_shift(user: CurrentUser, db: DB):
    """Открытая смена или null."""
    return shifts_service.current_shift(db, user)


@router.post("/open", response_model=ShiftOut, status_code=201)
def open_shift(admin: AdminUser, db: DB):
    return shifts_service.open_shift(db, admin)


@router.post("/close", response_model=ReportOut)
def close_shift(data: CloseShiftIn, admin: AdminUser, db: DB, background: BackgroundTasks):
    """Закрыть день: админ вводит, сколько наличных насчитал в кассе.
    Если ИИ подключён — после ответа он в фоне проверит смену на подозрительное."""
    report = shifts_service.close_shift(db, admin, data)
    if ai_service.is_enabled():
        background.add_task(ai_service.review_shift_background, admin.wash_id, report.cash.shift_id)
    return report


@router.get("", response_model=list[ShiftListItem])
def history(admin: AdminUser, db: DB):
    return shifts_service.history(db, admin)
