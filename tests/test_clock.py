"""Время мойки: «сегодня» считается по Душанбе, а не по часам сервера."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.core import clock
from app.services import reports


def test_clock_is_dushanbe_time():
    expected = datetime.now(ZoneInfo("Asia/Dushanbe")).replace(tzinfo=None)
    assert abs(clock.now() - expected) < timedelta(seconds=5)
    assert clock.now().tzinfo is None  # в базе храним без пояса


def test_periods_use_wash_day(monkeypatch):
    # 00:30 по Душанбе 2 декабря = 19:30 UTC 1 декабря. «Сегодня» должно быть 2 декабря.
    monkeypatch.setattr(clock, "now", lambda: datetime(2026, 12, 2, 0, 30))
    start, end = reports.period_range("day")
    assert (start, end) == (datetime(2026, 12, 2), datetime(2026, 12, 3))
    start, _ = reports.period_range("month")
    assert start == datetime(2026, 12, 1)
    start, _ = reports.period_range("week")
    assert start == datetime(2026, 11, 26)
