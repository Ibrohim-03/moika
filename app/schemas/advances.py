from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AdvanceIn(BaseModel):
    washer_id: int
    # Минус — исправление ошибки в уже закрытой смене (например, мойщик вернул аванс)
    amount: int = Field(ge=-1000000, le=1000000)
    note: str = Field(default="", max_length=200)

    @model_validator(mode="after")
    def check_amount(self):
        if self.amount == 0:
            raise ValueError("Сумма не может быть 0")
        if self.amount < 0 and len(self.note.strip()) < 3:
            raise ValueError("Для исправления с минусом напишите причину в комментарии")
        return self


class AdvanceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    washer_id: int
    washer_name: str
    amount: int
    note: str
    created_at: datetime
