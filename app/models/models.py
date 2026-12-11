from datetime import datetime

from sqlalchemy import ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core import clock
from app.db.database import Base

# Все created_at / opened_at — время мойки (Asia/Dushanbe), а не время сервера: см. app/core/clock.py


class CarWash(Base):
    """Мойка. Мойки создаёт суперадмин."""
    __tablename__ = "car_washes"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    is_active: Mapped[bool] = mapped_column(default=True)  # False — мойка отключена (не заплатила)
    created_at: Mapped[datetime] = mapped_column(default=clock.now)
    # Настройки для очереди и онлайн-записи
    address: Mapped[str] = mapped_column(String(200), default="")
    phone: Mapped[str] = mapped_column(String(30), default="")
    boxes: Mapped[int] = mapped_column(default=2)              # сколько машин моют одновременно
    open_time: Mapped[str] = mapped_column(String(5), default="08:00")
    close_time: Mapped[str] = mapped_column(String(5), default="20:00")
    slot_minutes: Mapped[int] = mapped_column(default=60)      # длина одной записи онлайн
    booking_enabled: Mapped[bool] = mapped_column(default=False)
    # Секретная часть публичной ссылки мойки (/book.html?w=...). Без неё страницу записи не открыть
    public_token: Mapped[str | None] = mapped_column(String(32), default=None)

    __table_args__ = (Index("uq_car_washes_public_token", "public_token", unique=True),)


class User(Base):
    """role = "superadmin" (хозяин сайта), "admin" (админ мойки) или "washer" (мойщик).
    У суперадмина нет мойки — wash_id пустой."""
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    wash_id: Mapped[int | None] = mapped_column(ForeignKey("car_washes.id"))
    username: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(10), default="washer")
    percent: Mapped[int] = mapped_column(default=60)  # доля мойщика, %
    phone: Mapped[str] = mapped_column(String(30), default="")
    is_active: Mapped[bool] = mapped_column(default=True)
    # Версия токенов: +1 при смене пароля или «выйти на всех устройствах» — старые токены перестают работать
    token_version: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(default=clock.now)

    wash: Mapped[CarWash | None] = relationship()


class Service(Base):
    """Услуга и её цена.
    kind — какую картинку рисовать: sedan, suv, van, truck, foam, interior"""
    __tablename__ = "services"

    id: Mapped[int] = mapped_column(primary_key=True)
    wash_id: Mapped[int] = mapped_column(ForeignKey("car_washes.id"))
    name: Mapped[str] = mapped_column(String(60))
    price: Mapped[int]
    kind: Mapped[str] = mapped_column(String(20), default="sedan")
    is_active: Mapped[bool] = mapped_column(default=True)
    duration_minutes: Mapped[int] = mapped_column(default=30)  # для очереди: примерное время ожидания


class Shift(Base):
    """Смена (рабочий день). closed_at пустой — смена открыта.
    Касса: opening_cash — сколько наличных было в кассе утром,
    cash_expected — сколько должно быть вечером по расчёту, cash_actual — сколько насчитал админ."""
    __tablename__ = "shifts"
    __table_args__ = (
        # Только одна открытая смена на мойку — гарантирует сама база (даже при двойном нажатии)
        Index("uq_shifts_one_open", "wash_id", unique=True,
              sqlite_where=text("closed_at IS NULL"), postgresql_where=text("closed_at IS NULL")),
        Index("ix_shifts_wash_opened", "wash_id", "opened_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    wash_id: Mapped[int] = mapped_column(ForeignKey("car_washes.id"))
    opened_at: Mapped[datetime] = mapped_column(default=clock.now)
    closed_at: Mapped[datetime | None] = mapped_column(default=None)
    opening_cash: Mapped[int] = mapped_column(default=0)
    cash_expected: Mapped[int | None] = mapped_column(default=None)
    cash_actual: Mapped[int | None] = mapped_column(default=None)
    closed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), default=None)

    closed_by: Mapped["User | None"] = relationship()

    @property
    def closed_by_name(self) -> str | None:
        return self.closed_by.full_name if self.closed_by else None


class Customer(Base):
    """Клиент мойки (CRM). Персональные данные видит только админ своей мойки.
    anonymized_at — данные стёрты по просьбе клиента: остаётся только статистика без имени и телефона."""
    __tablename__ = "customers"
    __table_args__ = (Index("ix_customers_wash_phone", "wash_id", "phone"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    wash_id: Mapped[int] = mapped_column(ForeignKey("car_washes.id"))
    name: Mapped[str] = mapped_column(String(100), default="")
    phone: Mapped[str] = mapped_column(String(30), default="")
    discount_percent: Mapped[int] = mapped_column(default=0)   # личная скидка, %
    marketing_consent: Mapped[bool] = mapped_column(default=False)  # согласие на сообщения об акциях
    consent_at: Mapped[datetime | None] = mapped_column(default=None)
    note: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = mapped_column(default=clock.now)
    anonymized_at: Mapped[datetime | None] = mapped_column(default=None)


class Vehicle(Base):
    """Автомобиль. plate — номер без пробелов, заглавными: по нему узнаём постоянного клиента."""
    __tablename__ = "vehicles"
    __table_args__ = (Index("uq_vehicles_wash_plate", "wash_id", "plate", unique=True),)

    id: Mapped[int] = mapped_column(primary_key=True)
    wash_id: Mapped[int] = mapped_column(ForeignKey("car_washes.id"))
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"), default=None)
    plate: Mapped[str] = mapped_column(String(20))
    make: Mapped[str] = mapped_column(String(40), default="")    # марка: Toyota
    model: Mapped[str] = mapped_column(String(40), default="")   # модель: Camry
    color: Mapped[str] = mapped_column(String(30), default="")
    created_at: Mapped[datetime] = mapped_column(default=clock.now)


ORDER_STATUSES = ["waiting", "accepted", "in_progress", "quality_check", "ready", "done", "cancelled"]


class Order(Base):
    """Заказ: одна машина, одна или несколько услуг (строки — Record), исполнители, скидка, оплаты.
    status — где машина в очереди; оплата хранится отдельно (таблица payments)."""
    __tablename__ = "orders"
    __table_args__ = (
        Index("uq_orders_wash_number", "wash_id", "number", unique=True),
        Index("ix_orders_wash_created", "wash_id", "created_at"),
        Index("ix_orders_shift", "shift_id"),
        Index("ix_orders_customer", "customer_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    wash_id: Mapped[int] = mapped_column(ForeignKey("car_washes.id"))
    number: Mapped[int]                                          # №1042 — свой счётчик у каждой мойки
    shift_id: Mapped[int] = mapped_column(ForeignKey("shifts.id"))
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"), default=None)
    vehicle_id: Mapped[int | None] = mapped_column(ForeignKey("vehicles.id"), default=None)
    car_number: Mapped[str] = mapped_column(String(20), default="")
    status: Mapped[str] = mapped_column(String(20), default="waiting")
    discount: Mapped[int] = mapped_column(default=0)            # скидка в сомони на весь заказ
    comment: Mapped[str] = mapped_column(String(300), default="")
    cancel_reason: Mapped[str] = mapped_column(String(200), default="")
    # Секрет для ссылки клиента «статус и чек» — по нему не угадать чужой заказ
    public_token: Mapped[str] = mapped_column(String(32), unique=True)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), default=None)
    created_at: Mapped[datetime] = mapped_column(default=clock.now)
    updated_at: Mapped[datetime] = mapped_column(default=clock.now)

    items: Mapped[list["Record"]] = relationship(order_by="Record.id", back_populates="order")
    payments: Mapped[list["Payment"]] = relationship(order_by="Payment.id", back_populates="order")
    customer: Mapped[Customer | None] = relationship()
    vehicle: Mapped[Vehicle | None] = relationship()

    @property
    def active_items(self) -> list["Record"]:
        return [r for r in self.items if not r.is_cancelled]

    @property
    def total(self) -> int:
        """К оплате: сумма услуг (цены уже со скидкой)."""
        return 0 if self.status == "cancelled" else sum(r.price for r in self.active_items)

    @property
    def paid(self) -> int:
        """Фактически оплачено: оплаты минус возвраты."""
        return sum(p.amount for p in self.payments)

    @property
    def balance(self) -> int:
        """Сколько клиент ещё должен (0 — оплачено)."""
        return self.total - self.paid

    @property
    def payment_status(self) -> str:
        if self.status == "cancelled":
            return "refunded" if self.payments else "none"
        if self.total == 0 or self.paid >= self.total:
            return "paid"
        return "partial" if self.paid > 0 else "unpaid"


class OrderEvent(Base):
    """История статусов заказа: кто и когда перевёл, причина отмены."""
    __tablename__ = "order_events"
    __table_args__ = (Index("ix_order_events_order", "order_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"))
    status: Mapped[str] = mapped_column(String(20))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), default=None)
    note: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(default=clock.now)

    user: Mapped["User | None"] = relationship()


class Payment(Base):
    """Оплата заказа. Один заказ — одна или несколько оплат (частичная, комбинированная).
    Возврат — оплата с минусом. shift_id — в кассу какой смены пришли деньги (наличные — только в открытую смену)."""
    __tablename__ = "payments"
    __table_args__ = (
        Index("ix_payments_shift", "shift_id"),
        Index("ix_payments_order", "order_id"),
        Index("ix_payments_wash_created", "wash_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    wash_id: Mapped[int] = mapped_column(ForeignKey("car_washes.id"))
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"))
    shift_id: Mapped[int | None] = mapped_column(ForeignKey("shifts.id"), default=None)
    method: Mapped[str] = mapped_column(String(10))   # cash / transfer / qr
    amount: Mapped[int]                               # минус — возврат
    note: Mapped[str] = mapped_column(String(200), default="")
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), default=None)
    created_at: Mapped[datetime] = mapped_column(default=clock.now)

    order: Mapped[Order] = relationship(back_populates="payments")


class ClientAccount(Base):
    """Личный кабинет клиента: вход по телефону и паролю, запись на любую мойку сервиса.
    Это НЕ сотрудник — отдельная таблица и отдельный тип токена.
    В CRM каждой мойки клиент появляется как Customer с тем же телефоном."""
    __tablename__ = "client_accounts"
    __table_args__ = (Index("uq_client_accounts_phone", "phone", unique=True),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str] = mapped_column(String(30))            # логин: только цифры и «+»
    hashed_password: Mapped[str] = mapped_column(String(255))
    marketing_consent: Mapped[bool] = mapped_column(default=False)
    token_version: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(default=clock.now)


class Booking(Base):
    """Онлайн-запись клиента на время. slot_no — номер бокса в этом слоте.
    Уникальный индекс не даёт записать двоих в один бокс на одно время (проверяет сама база)."""
    __tablename__ = "bookings"
    __table_args__ = (
        Index("uq_bookings_slot", "wash_id", "starts_at", "slot_no", unique=True,
              sqlite_where=text("status != 'cancelled'"), postgresql_where=text("status != 'cancelled'")),
        Index("ix_bookings_wash_start", "wash_id", "starts_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    wash_id: Mapped[int] = mapped_column(ForeignKey("car_washes.id"))
    token: Mapped[str] = mapped_column(String(32), unique=True)   # личная ссылка клиента: перенос и отмена
    starts_at: Mapped[datetime]
    slot_no: Mapped[int]
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"), default=None)
    customer_name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str] = mapped_column(String(30))
    car_number: Mapped[str] = mapped_column(String(20), default="")
    service_ids: Mapped[str] = mapped_column(String(200), default="")    # «3,5» — услуги на момент записи
    services_text: Mapped[str] = mapped_column(String(300), default="")  # «Легковая, Химчистка»
    estimate: Mapped[int] = mapped_column(default=0)                     # предварительная стоимость
    status: Mapped[str] = mapped_column(String(15), default="booked")    # booked / arrived / cancelled / no_show
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id"), default=None)
    client_id: Mapped[int | None] = mapped_column(ForeignKey("client_accounts.id"), default=None)  # из кабинета
    created_at: Mapped[datetime] = mapped_column(default=clock.now)


class Record(Base):
    """Строка заказа — одна услуга одного мойщика (раньше — «одна помытая машина»).
    Название, цену и процент копируем: если потом цену поменяют, старые записи не изменятся.
    price — цена со скидкой (из неё считается доля мойщика), list_price — цена по прайсу."""
    __tablename__ = "records"
    __table_args__ = (
        Index("ix_records_wash_created", "wash_id", "created_at"),
        Index("ix_records_shift", "shift_id"),
        Index("ix_records_washer_created", "washer_id", "created_at"),
        Index("ix_records_order", "order_id"),
        # Защита от двойной записи: один и тот же ключ от браузера — только одна машина
        Index("uq_records_client_key", "wash_id", "client_key", unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    wash_id: Mapped[int] = mapped_column(ForeignKey("car_washes.id"))
    shift_id: Mapped[int] = mapped_column(ForeignKey("shifts.id"))
    washer_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"))
    service_name: Mapped[str] = mapped_column(String(60))
    service_kind: Mapped[str] = mapped_column(String(20), default="sedan")
    price: Mapped[int]
    percent: Mapped[int]  # доля мойщика на момент мойки
    car_number: Mapped[str] = mapped_column(String(20), default="")
    created_at: Mapped[datetime] = mapped_column(default=clock.now)
    # Оплата: cash — наличные, transfer — перевод, debt — в долг (заплатит потом)
    payment: Mapped[str] = mapped_column(String(10), default="cash")
    # Когда и как погасили долг. paid_shift_id — в какую смену деньги попали в кассу
    paid_at: Mapped[datetime | None] = mapped_column(default=None)
    paid_method: Mapped[str | None] = mapped_column(String(10), default=None)
    paid_shift_id: Mapped[int | None] = mapped_column(ForeignKey("shifts.id"), default=None)
    # Случайный ключ, который браузер присылает с запросом (заголовок Idempotency-Key)
    client_key: Mapped[str | None] = mapped_column(String(64), default=None)
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id"), default=None)
    list_price: Mapped[int | None] = mapped_column(default=None)   # цена по прайсу до скидки
    is_cancelled: Mapped[bool] = mapped_column(default=False)      # отменена — не входит в отчёты

    washer: Mapped[User] = relationship()
    order: Mapped["Order | None"] = relationship(back_populates="items")

    @property
    def washer_name(self) -> str:
        return self.washer.full_name

    @property
    def washer_share(self) -> float:
        return round(self.price * self.percent / 100, 2)

    @property
    def admin_share(self) -> float:
        return round(self.price - self.washer_share, 2)

    @property
    def order_number(self) -> int | None:
        return self.order.number if self.order else None

    @property
    def unpaid(self) -> int:
        return max(self.order.balance, 0) if self.order else 0


class Advance(Base):
    """Аванс: «взял 100 вперёд» — вычитается из зарплаты мойщика.
    Сумма с минусом — исправление ошибки в уже закрытой смене (вернул аванс / ошиблись суммой)."""
    __tablename__ = "advances"
    __table_args__ = (Index("ix_advances_wash_created", "wash_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    wash_id: Mapped[int] = mapped_column(ForeignKey("car_washes.id"))
    washer_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    amount: Mapped[int]
    note: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(default=clock.now)

    washer: Mapped[User] = relationship()

    @property
    def washer_name(self) -> str:
        return self.washer.full_name


class Expense(Base):
    """Расход мойки: химия, вода, свет... Сумма с минусом — исправление ошибки в закрытой смене."""
    __tablename__ = "expenses"
    __table_args__ = (Index("ix_expenses_wash_created", "wash_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    wash_id: Mapped[int] = mapped_column(ForeignKey("car_washes.id"))
    title: Mapped[str] = mapped_column(String(100))
    amount: Mapped[int]
    from_cash: Mapped[bool] = mapped_column(default=True)  # оплачено наличными из кассы
    created_at: Mapped[datetime] = mapped_column(default=clock.now)


class AuditEvent(Base):
    """Журнал действий с деньгами и настройками: кто, когда, что сделал, сумма.
    Нужен владельцу и ИИ-проверке: удалить наличную машину и забрать деньги — частый способ воровства."""
    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_wash_created", "wash_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    wash_id: Mapped[int] = mapped_column(ForeignKey("car_washes.id"))
    shift_id: Mapped[int | None] = mapped_column(ForeignKey("shifts.id"), default=None)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(30))       # см. AUDIT_KINDS в app/services/audit.py
    details: Mapped[str] = mapped_column(String(300), default="")
    amount: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(default=clock.now)

    user: Mapped[User] = relationship()


class AiReview(Base):
    """Вывод ИИ о смене: уровень риска и пункты для владельца."""
    __tablename__ = "ai_reviews"

    id: Mapped[int] = mapped_column(primary_key=True)
    wash_id: Mapped[int] = mapped_column(ForeignKey("car_washes.id"))
    shift_id: Mapped[int] = mapped_column(ForeignKey("shifts.id"))
    risk: Mapped[str] = mapped_column(String(10))       # low / medium / high / error
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=clock.now)


class Collection(Base):
    """Инкассация: владелец забрал наличные из кассы."""
    __tablename__ = "collections"

    id: Mapped[int] = mapped_column(primary_key=True)
    wash_id: Mapped[int] = mapped_column(ForeignKey("car_washes.id"))
    shift_id: Mapped[int] = mapped_column(ForeignKey("shifts.id"))
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    amount: Mapped[int]
    note: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(default=clock.now)

    created_by: Mapped[User] = relationship()

    @property
    def created_by_name(self) -> str:
        return self.created_by.full_name


class LoginAttempt(Base):
    """Неудачные попытки входа — для защиты от подбора пароля.
    Храним в базе (а не в памяти), чтобы защита работала и после перезапуска, и на нескольких серверах."""
    __tablename__ = "login_attempts"
    __table_args__ = (Index("ix_login_attempts_user_time", "username", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(60))
    ip: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(default=clock.now)
