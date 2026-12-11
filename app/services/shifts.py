from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import clock
from app.models import Shift, User
from app.repositories import shifts as shifts_repo
from app.schemas.reports import ReportOut
from app.schemas.shifts import CloseShiftIn, ShiftListItem
from app.services import audit
from app.services import cash as cash_service
from app.services import reports as reports_service


def current_shift(db: Session, user: User) -> Shift | None:
    return shifts_repo.get_open_shift(db, user.wash_id)


def open_shift(db: Session, admin: User) -> Shift:
    """Утром: «Начать день». В кассе — остаток со вчерашнего вечера."""
    if shifts_repo.get_open_shift(db, admin.wash_id):
        raise HTTPException(400, "Смена уже открыта")
    opening = cash_service.opening_cash_for_new_shift(db, admin.wash_id)
    try:
        shift = shifts_repo.create_shift(db, admin.wash_id, opening)
    except IntegrityError:
        # Двойное нажатие: вторую открытую смену не пустил уникальный индекс в базе
        db.rollback()
        raise HTTPException(400, "Смена уже открыта")
    audit.log(db, admin, "shift_opened", f"утром в кассе {opening} сом.", opening, shift_id=shift.id)
    db.commit()
    return shift


def close_shift(db: Session, admin: User, data: CloseShiftIn) -> ReportOut:
    """Вечером: «Закрыть день». Админ вводит, сколько наличных в кассе,
    сайт сравнивает с расчётом. После этого записи менять нельзя. Возвращает расчёт."""
    shift = shifts_repo.get_open_shift(db, admin.wash_id)
    if shift is None:
        raise HTTPException(400, "Нет открытой смены")
    shift.closed_at = clock.now()
    shift.cash_expected = cash_service.cash_summary(db, admin.wash_id, shift).expected
    shift.cash_actual = data.cash_actual
    shift.closed_by_id = admin.id
    diff = shift.cash_actual - shift.cash_expected
    result = "касса сошлась" if diff == 0 else f"недостача {-diff} сом." if diff < 0 else f"излишек {diff} сом."
    audit.log(db, admin, "shift_closed", f"должно {shift.cash_expected}, насчитали {shift.cash_actual}: {result}",
              diff, shift_id=shift.id)
    shifts_repo.save(db, shift)
    return reports_service.shift_report(db, admin.wash_id, shift)


def history(db: Session, admin: User) -> list[ShiftListItem]:
    rows = shifts_repo.list_shifts_with_totals(db, admin.wash_id)
    return [
        ShiftListItem(
            id=shift.id,
            opened_at=shift.opened_at,
            closed_at=shift.closed_at,
            opening_cash=shift.opening_cash,
            cash_expected=shift.cash_expected,
            cash_actual=shift.cash_actual,
            closed_by_name=shift.closed_by_name,
            cars=cars,
            total=total,
        )
        for shift, cars, total in rows
    ]
