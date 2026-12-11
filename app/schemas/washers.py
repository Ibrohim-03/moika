from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class WasherCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    username: str = Field(min_length=3, max_length=30, pattern=r"^[a-zA-Z0-9_.]+$")
    password: str = Field(min_length=4, max_length=128)
    percent: int = Field(default=60, ge=0, le=100)
    phone: str = Field(default="", max_length=30)


class WasherUpdate(BaseModel):
    """Все поля необязательные: меняем только то, что прислали."""
    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    percent: int | None = Field(default=None, ge=0, le=100)
    phone: str | None = Field(default=None, max_length=30)
    password: str | None = Field(default=None, min_length=4, max_length=128)
    is_active: bool | None = None


class WasherOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    full_name: str
    percent: int
    phone: str
    is_active: bool
    created_at: datetime
