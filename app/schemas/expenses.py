from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ExpenseIn(BaseModel):
    title: str = Field(min_length=2, max_length=100)
    # Минус — исправление ошибки в уже закрытой смене (например, вернули деньги за химию)
    amount: int = Field(ge=-10000000, le=10000000)
    from_cash: bool = True  # False — оплачено не из кассы (перевод, с карты владельца)

    @model_validator(mode="after")
    def check_amount(self):
        if self.amount == 0:
            raise ValueError("Сумма не может быть 0")
        return self


class ExpenseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    amount: int
    from_cash: bool
    created_at: datetime
