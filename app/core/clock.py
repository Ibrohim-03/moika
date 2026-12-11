"""Часы мойки.

Все даты в базе хранятся как местное время мойки (по умолчанию Asia/Dushanbe) без пояса.
Раньше бралось время сервера: у Render это UTC, и «сегодня» начиналось в 05:00 по Душанбе.
Теперь время одинаковое на любом сервере."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.core.config import settings

TZ = ZoneInfo(settings.TIMEZONE)


def now() -> datetime:
    """Сейчас по времени мойки (без пояса — так оно хранится в базе)."""
    return datetime.now(TZ).replace(tzinfo=None)


def today() -> date:
    return now().date()
