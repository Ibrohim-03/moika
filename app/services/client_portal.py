"""Личный кабинет клиента: регистрация, вход, выбор мойки, запись на услугу, мои записи и заказы.

Клиент — отдельная учётная запись (не сотрудник). Видит только свои записи и заказы.
Записываясь, он попадает в CRM выбранной мойки (по номеру телефона)."""
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.auth.security import DUMMY_HASH, create_access_token, hash_password, verify_password
from app.core import clock
from app.core.config import settings
from app.models import Booking, CarWash, ClientAccount, Customer, Order, Service
from app.repositories import auth as auth_repo
from app.schemas.orders import STATUS_LABELS, BookingIn, MoveBookingIn
from app.services import bookings as bookings_service
from app.services import customers as customers_service

BOOKING_LABELS = {"booked": "Вы записаны", "arrived": "Вы приехали", "cancelled": "Отменена", "no_show": "Пропущена"}


# ---------- Регистрация и вход ----------

def register(db: Session, name: str, phone: str, password: str, consent: bool) -> str:
    phone = customers_service.norm_phone(phone)
    if len(phone.lstrip("+")) < 7:
        raise HTTPException(422, "Проверьте номер телефона")
    client = ClientAccount(name=name.strip(), phone=phone, hashed_password=hash_password(password),
                           marketing_consent=consent)
    db.add(client)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Этот телефон уже зарегистрирован — войдите")
    return create_access_token(client.id, client.token_version, kind="client")


def login(db: Session, phone: str, password: str, ip: str = "") -> str:
    """Та же защита от подбора, что у сотрудников: 5 неудач за 15 минут — пауза."""
    phone = customers_service.norm_phone(phone)
    key = f"client:{phone}"[:60]
    window = clock.now() - timedelta(minutes=settings.LOGIN_WINDOW_MINUTES)
    if auth_repo.count_failed_logins(db, key, window) >= settings.LOGIN_MAX_FAILS:
        raise HTTPException(429, f"Слишком много неудачных попыток. Попробуйте через {settings.LOGIN_WINDOW_MINUTES} минут")
    client = db.scalar(select(ClientAccount).where(ClientAccount.phone == phone))
    ok = verify_password(password, client.hashed_password if client else DUMMY_HASH)
    if client is None or not ok:
        auth_repo.add_failed_login(db, key, ip[:64])
        raise HTTPException(401, "Неверный телефон или пароль")
    auth_repo.clear_failed_logins(db, key)
    return create_access_token(client.id, client.token_version, kind="client")


def me(client: ClientAccount) -> dict:
    return {"id": client.id, "name": client.name, "phone": client.phone,
            "marketing_consent": client.marketing_consent, "created_at": client.created_at}


# ---------- Мойки ----------

def list_washes(db: Session) -> list[dict]:
    """Все мойки, которые принимают онлайн-запись."""
    washes = db.scalars(select(CarWash).where(CarWash.is_active, CarWash.booking_enabled).order_by(CarWash.name)).all()
    prices = {}
    for s in db.scalars(select(Service).where(Service.is_active, Service.wash_id.in_([w.id for w in washes]))):
        prices.setdefault(s.wash_id, []).append(s.price)
    return [{"id": w.id, "name": w.name, "address": w.address, "phone": w.phone,
             "open_time": w.open_time, "close_time": w.close_time,
             "services_count": len(prices.get(w.id, [])), "price_from": min(prices.get(w.id, [0]))}
            for w in washes]


def wash_detail(db: Session, wash_id: int) -> dict:
    wash = bookings_service.bookable_wash(db, wash_id)
    info = bookings_service.public_info(db, wash.public_token)
    info["id"] = wash.id
    return info


def slots(db: Session, wash_id: int, day: str) -> list[dict]:
    return bookings_service.slots_for(db, bookings_service.bookable_wash(db, wash_id), day)


# ---------- Записи ----------

def book(db: Session, client: ClientAccount, wash_id: int, day: str, time: str, service_ids: list[int],
         car_number: str) -> dict:
    wash = bookings_service.bookable_wash(db, wash_id)
    data = BookingIn(day=day, time=time, service_ids=service_ids, name=client.name, phone=client.phone,
                     car_number=car_number, consent=client.marketing_consent)
    booking = bookings_service.book_at(db, wash, data, client_id=client.id)
    return _booking_out(booking, wash)


def _booking_out(b: Booking, wash: CarWash) -> dict:
    return {"id": b.id, "token": b.token, "wash_id": wash.id, "wash_name": wash.name, "wash_address": wash.address,
            "wash_phone": wash.phone, "starts_at": b.starts_at, "services_text": b.services_text,
            "estimate": b.estimate, "car_number": b.car_number, "status": b.status,
            "status_label": BOOKING_LABELS.get(b.status, b.status),
            "can_change": b.status == "booked" and b.starts_at > clock.now()}


def my_bookings(db: Session, client: ClientAccount) -> list[dict]:
    rows = db.execute(select(Booking, CarWash).join(CarWash, CarWash.id == Booking.wash_id)
                      .where(Booking.client_id == client.id)
                      .order_by(Booking.starts_at.desc()).limit(50)).all()
    return [_booking_out(b, w) for b, w in rows]


def _mine(db: Session, client: ClientAccount, booking_id: int) -> Booking:
    booking = db.scalar(select(Booking).where(Booking.id == booking_id, Booking.client_id == client.id))
    if booking is None:
        raise HTTPException(404, "Запись не найдена")  # чужую запись не видно, как будто её нет
    return booking


def cancel(db: Session, client: ClientAccount, booking_id: int) -> dict:
    booking = _mine(db, client, booking_id)
    bookings_service.cancel_booking(db, booking.token)
    return _booking_out(booking, db.get(CarWash, booking.wash_id))


def move(db: Session, client: ClientAccount, booking_id: int, data: MoveBookingIn) -> dict:
    booking = _mine(db, client, booking_id)
    bookings_service.move_booking(db, booking.token, data)
    return _booking_out(booking, db.get(CarWash, booking.wash_id))


# ---------- Заказы (по телефону во всех мойках) ----------

def my_orders(db: Session, client: ClientAccount) -> list[dict]:
    """Заказы, оформленные на телефон клиента в любой мойке: статус и ссылка на чек."""
    orders = db.scalars(
        select(Order).options(selectinload(Order.items), selectinload(Order.payments))
        .join(Customer, Customer.id == Order.customer_id)
        .where(Customer.phone == client.phone, Customer.anonymized_at.is_(None))
        .order_by(Order.created_at.desc()).limit(30)
    ).all()
    names = {w.id: w.name for w in db.scalars(select(CarWash).where(CarWash.id.in_({o.wash_id for o in orders})))}
    return [{"number": o.number, "wash_name": names.get(o.wash_id, ""), "car_number": o.car_number,
             "status": o.status, "status_label": STATUS_LABELS[o.status], "total": o.total, "balance": o.balance,
             "services": ", ".join(r.service_name for r in o.active_items), "created_at": o.created_at,
             "public_token": o.public_token} for o in orders]
