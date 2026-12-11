"""Авторасчёт: кто сколько заработал (40% админу / 60% мойщику)."""
from datetime import date, datetime, time, timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core import clock
from app.models import Shift, User
from app.repositories import records as records_repo
from app.repositories import reports as reports_repo
from app.repositories import shifts as shifts_repo
from app.repositories import washers as washers_repo
from app.schemas.reports import DayRow, MyPeriod, MyStats, ReportOut, ServiceRow, Totals, WasherRow
from app.services import cash as cash_service


def period_range(period: str) -> tuple[datetime, datetime]:
    """day — сегодня, week — последние 7 дней, month — с 1-го числа."""
    today = clock.today()
    if period == "week":
        start = today - timedelta(days=6)
    elif period == "month":
        start = today.replace(day=1)
    else:
        start = today
    end = today + timedelta(days=1)
    return datetime.combine(start, time.min), datetime.combine(end, time.min)


def build_report(
    db: Session, wash_id: int, period: str, start: datetime, end: datetime, shift_id: int | None = None
) -> ReportOut:
    advances = reports_repo.advances_by_washer(db, wash_id, start, end)

    # Доли по мойщикам: SUM(цена × процент) / 100
    sums = {}
    for washer_id, cars, total, share_x100 in reports_repo.by_washer(db, wash_id, start, end, shift_id):
        sums[washer_id] = (cars, total, round(share_x100 / 100, 2))

    washers = []
    for w in washers_repo.list_washers(db, wash_id):
        cars, total, washer_share = sums.get(w.id, (0, 0, 0))
        advance = advances.get(w.id, 0)
        if not w.is_active and cars == 0 and advance == 0:
            continue  # уволенных без данных не показываем
        washers.append(
            WasherRow(
                washer_id=w.id,
                full_name=w.full_name,
                percent=w.percent,
                cars=cars,
                total=total,
                washer_share=washer_share,
                admin_share=round(total - washer_share, 2),
                advances=advance,
                to_pay=round(washer_share - advance, 2),
            )
        )
    washers.sort(key=lambda row: row.total, reverse=True)

    services = [
        ServiceRow(name=name, kind=kind, cars=cars, total=total)
        for name, kind, cars, total in reports_repo.by_service(db, wash_id, start, end, shift_id)
    ]
    days = [
        DayRow(day=str(day), cars=cars, total=total)
        for day, cars, total in reports_repo.by_day(db, wash_id, start, end, shift_id)
    ]

    expenses = reports_repo.expenses_sum(db, wash_id, start, end)
    payments = reports_repo.payments_by_method(db, wash_id, start, end, shift_id)
    unpaid = reports_repo.outstanding(db, wash_id, start, end, shift_id)
    admin_share = round(sum(r.admin_share for r in washers), 2)
    totals = Totals(
        cars=sum(r.cars for r in washers),
        total=sum(r.total for r in washers),
        washer_share=round(sum(r.washer_share for r in washers), 2),
        admin_share=admin_share,
        advances=sum(r.advances for r in washers),
        expenses=expenses,
        profit=round(admin_share - expenses, 2),
        paid_cash=payments.get("cash", 0),
        paid_transfer=payments.get("transfer", 0),
        paid_qr=payments.get("qr", 0),
        paid_debt=unpaid,
    )
    return ReportOut(
        period=period, date_from=start, date_to=end,
        washers=washers, services=services, days=days, totals=totals,
    )


def shift_report(db: Session, wash_id: int, shift: Shift) -> ReportOut:
    end = shift.closed_at or clock.now() + timedelta(minutes=1)
    report = build_report(db, wash_id, "shift", shift.opened_at, end, shift.id)
    report.cash = cash_service.cash_summary(db, wash_id, shift)
    return report


def get_report(db: Session, admin: User, period: str, shift_id: int | None) -> ReportOut:
    if period == "shift":
        if shift_id is None:
            shift = shifts_repo.get_open_shift(db, admin.wash_id)
        else:
            shift = shifts_repo.get_shift(db, admin.wash_id, shift_id)
        if shift is None:
            raise HTTPException(404, "Смена не найдена")
        return shift_report(db, admin.wash_id, shift)

    start, end = period_range(period)
    return build_report(db, admin.wash_id, period, start, end)


def my_stats(db: Session, washer: User) -> MyStats:
    """Мойщик видит только свои машины и свои деньги."""
    day_start, day_end = period_range("day")
    month_start, month_end = period_range("month")

    cars, total, share_x100 = reports_repo.washer_totals(db, washer.id, day_start, day_end)
    today = MyPeriod(cars=cars, total=total, earned=round(share_x100 / 100, 2))

    cars, total, share_x100 = reports_repo.washer_totals(db, washer.id, month_start, month_end)
    month = MyPeriod(cars=cars, total=total, earned=round(share_x100 / 100, 2))

    advances = reports_repo.advances_of_washer(db, washer.id, month_start, month_end)
    return MyStats(
        full_name=washer.full_name,
        percent=washer.percent,
        shift_open=shifts_repo.get_open_shift(db, washer.wash_id) is not None,
        today=today,
        month=month,
        month_advances=advances,
        month_to_pay=round(month.earned - advances, 2),
        records=records_repo.list_by_washer(db, washer.id, day_start, day_end),
    )
