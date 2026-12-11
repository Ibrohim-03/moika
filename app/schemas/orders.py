from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

OrderStatus = Literal["waiting", "accepted", "in_progress", "quality_check", "ready", "done"]
PayMethod = Literal["cash", "transfer", "qr"]

STATUS_LABELS = {
    "waiting": "Ожидает", "accepted": "Принят", "in_progress": "В работе",
    "quality_check": "Проверка качества", "ready": "Готов", "done": "Выдан", "cancelled": "Отменён",
}
PAYMENT_LABELS = {"paid": "Оплачен", "partial": "Оплачен частично", "unpaid": "Не оплачен",
                  "refunded": "Возврат", "none": "—"}
METHOD_LABELS = {"cash": "Наличные", "transfer": "Перевод", "qr": "QR"}


class OrderItemIn(BaseModel):
    service_id: int
    washer_id: int


class PaymentIn(BaseModel):
    method: PayMethod
    amount: int = Field(gt=0, le=10000000)


class OrderIn(BaseModel):
    """Новый заказ: машина, услуги с исполнителями, скидка, оплаты сразу (можно частично или без оплаты)."""
    items: list[OrderItemIn] = Field(min_length=1, max_length=20)
    car_number: str = Field(default="", max_length=20)
    customer_id: int | None = None
    customer_name: str = Field(default="", max_length=100)  # новый клиент — создадим карточку
    phone: str = Field(default="", max_length=30)
    make: str = Field(default="", max_length=40)
    model: str = Field(default="", max_length=40)
    color: str = Field(default="", max_length=30)
    discount: int | None = Field(default=None, ge=0, le=10000000)  # None — личная скидка клиента
    comment: str = Field(default="", max_length=300)
    status: OrderStatus = "waiting"
    payments: list[PaymentIn] = Field(default_factory=list, max_length=5)
    booking_id: int | None = None  # заказ из онлайн-записи


class StatusIn(BaseModel):
    status: OrderStatus
    note: str = Field(default="", max_length=200)


class CancelIn(BaseModel):
    reason: str = Field(min_length=3, max_length=200)


class RefundIn(BaseModel):
    method: PayMethod
    amount: int = Field(gt=0, le=10000000)
    reason: str = Field(min_length=3, max_length=200)


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    service_name: str
    service_kind: str
    washer_id: int
    washer_name: str
    list_price: int | None
    price: int
    percent: int
    washer_share: float
    is_cancelled: bool


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    method: str
    amount: int
    note: str
    shift_id: int | None
    created_at: datetime


class OrderEventOut(BaseModel):
    status: str
    label: str
    note: str
    user_name: str | None
    created_at: datetime


class OrderOut(BaseModel):
    id: int
    number: int
    shift_id: int
    status: str
    status_label: str
    car_number: str
    vehicle: str               # «Toyota Camry, белый»
    customer_id: int | None
    customer_name: str
    customer_phone: str
    discount: int
    comment: str
    cancel_reason: str
    total: int
    paid: int
    balance: int
    payment_status: str
    payment_label: str
    public_token: str
    items: list[OrderItemOut]
    payments: list[PaymentOut]
    created_at: datetime
    updated_at: datetime
    wait_minutes: int | None = None   # сколько уже ждёт
    eta_minutes: int | None = None    # примерно через сколько освободится бокс


class OrderDetail(OrderOut):
    events: list[OrderEventOut]


class PublicOrder(BaseModel):
    """Что видит клиент по своей ссылке: без чужих данных, без имени и телефона."""
    wash_name: str
    wash_address: str
    wash_phone: str
    number: int
    status: str
    status_label: str
    steps: list[dict]          # шкала прогресса
    queue_position: int | None
    eta_minutes: int | None
    car_number: str
    items: list[dict]
    discount: int
    total: int
    paid: int
    balance: int
    payment_label: str
    payments: list[dict]
    created_at: datetime
    updated_at: datetime


# ---------- Клиенты ----------

class VehicleIn(BaseModel):
    plate: str = Field(min_length=2, max_length=20)
    make: str = Field(default="", max_length=40)
    model: str = Field(default="", max_length=40)
    color: str = Field(default="", max_length=30)


class VehicleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    plate: str
    make: str
    model: str
    color: str


class CustomerIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    phone: str = Field(default="", max_length=30)
    discount_percent: int = Field(default=0, ge=0, le=100)
    marketing_consent: bool = False
    note: str = Field(default="", max_length=300)
    vehicles: list[VehicleIn] = Field(default_factory=list, max_length=10)


class CustomerUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    phone: str | None = Field(default=None, max_length=30)
    discount_percent: int | None = Field(default=None, ge=0, le=100)
    marketing_consent: bool | None = None
    note: str | None = Field(default=None, max_length=300)


class CustomerOut(BaseModel):
    id: int
    name: str
    phone: str
    discount_percent: int
    marketing_consent: bool
    note: str
    anonymized: bool
    vehicles: list[VehicleOut]
    visits: int
    total: int
    avg_check: int
    last_visit: datetime | None
    segment: str          # new / regular / occasional / inactive
    segment_label: str
    created_at: datetime


class CustomerDetail(CustomerOut):
    favorite_services: list[dict]
    orders: list[OrderOut]


class PlateLookup(BaseModel):
    """Быстрая подсказка при записи: машина знакома? чей клиент? какая скидка?"""
    known: bool
    vehicle: VehicleOut | None
    customer: CustomerOut | None


# ---------- Онлайн-запись и настройки ----------

class WashSettings(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    address: str
    phone: str
    boxes: int
    open_time: str
    close_time: str
    slot_minutes: int
    booking_enabled: bool
    public_token: str | None


class WashSettingsUpdate(BaseModel):
    address: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=30)
    boxes: int | None = Field(default=None, ge=1, le=20)
    open_time: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    close_time: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    slot_minutes: int | None = Field(default=None, ge=15, le=240)
    booking_enabled: bool | None = None


class BookingIn(BaseModel):
    day: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    service_ids: list[int] = Field(min_length=1, max_length=10)
    name: str = Field(min_length=2, max_length=100)
    phone: str = Field(min_length=5, max_length=30)
    car_number: str = Field(default="", max_length=20)
    consent: bool = False  # согласие получать сообщения об акциях

    @model_validator(mode="after")
    def phone_digits(self):
        if sum(ch.isdigit() for ch in self.phone) < 5:
            raise ValueError("Проверьте номер телефона")
        return self


class MoveBookingIn(BaseModel):
    day: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    token: str
    starts_at: datetime
    slot_no: int
    customer_id: int | None
    customer_name: str
    phone: str
    car_number: str
    service_ids: str
    services_text: str
    estimate: int
    status: str
    order_id: int | None
    created_at: datetime


class BookingStatusIn(BaseModel):
    status: Literal["arrived", "no_show", "cancelled", "booked"]
