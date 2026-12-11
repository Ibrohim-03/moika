from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# Как заплатили: наличные, перевод, QR, в долг
Payment = Literal["cash", "transfer", "qr", "debt"]


class RecordIn(BaseModel):
    washer_id: int
    service_id: int
    car_number: str = Field(default="", max_length=20)
    payment: Payment = "cash"


class RecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    shift_id: int
    washer_id: int
    washer_name: str
    service_name: str
    service_kind: str
    price: int
    percent: int
    washer_share: float
    admin_share: float
    car_number: str
    payment: str              # cash / transfer / qr / debt / mixed — как оплатили при записи
    paid_at: datetime | None
    paid_method: str | None
    order_id: int | None
    order_number: int | None
    unpaid: int               # сколько ещё должны по заказу (0 — оплачено)
    created_at: datetime
