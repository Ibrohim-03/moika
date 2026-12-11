from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

USERNAME = r"^[a-zA-Z0-9_.]+$"


class WashCreate(BaseModel):
    """Новая мойка сразу с её админом."""
    wash_name: str = Field(min_length=2, max_length=100)
    admin_full_name: str = Field(min_length=2, max_length=100)
    username: str = Field(min_length=3, max_length=30, pattern=USERNAME)
    password: str = Field(min_length=6, max_length=128)


class WashUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    is_active: bool | None = None  # False — мойка отключена, никто из неё не войдёт


class AdminCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    username: str = Field(min_length=3, max_length=30, pattern=USERNAME)
    password: str = Field(min_length=6, max_length=128)


class AdminUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    password: str | None = Field(default=None, min_length=6, max_length=128)
    is_active: bool | None = None


class AdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    full_name: str
    is_active: bool


class WashCard(BaseModel):
    """Карточка мойки для суперадмина."""
    id: int
    name: str
    is_active: bool
    created_at: datetime
    admins: list[AdminOut]
    washers: int       # сколько мойщиков работает
    month_cars: int    # машин за этот месяц
    month_total: int   # выручка за этот месяц
