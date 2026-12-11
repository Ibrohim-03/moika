from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ShiftOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    opened_at: datetime
    closed_at: datetime | None
    opening_cash: int
    cash_expected: int | None
    cash_actual: int | None


class ShiftListItem(ShiftOut):
    """Для истории смен: сколько машин и денег было за смену, кто закрыл."""
    cars: int
    total: int
    closed_by_name: str | None


class CloseShiftIn(BaseModel):
    """Вечером админ пересчитывает наличные в кассе и вводит сумму."""
    cash_actual: int = Field(ge=0, le=100000000)
