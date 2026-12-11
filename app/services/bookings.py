"""Онлайн-запись клиентов и настройки мойки (боксы, часы работы).

Время делится на слоты длиной slot_minutes. В каждый слот помещается столько машин, сколько боксов.
Двойную запись не допускает сама база: уникальный индекс (мойка, время, номер бокса)."""
import io
import secrets
from datetime import date, datetime, time, timedelta

import segno
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import clock
from app.models import Booking, CarWash, Service, User
from app.schemas.orders import BookingIn, MoveBookingIn, WashSettingsUpdate
from app.services import customers as customers_service

DAYS_AHEAD = 14           # записаться можно на 2 недели вперёд
MAX_ACTIVE_PER_PHONE = 2  # защита от «записал всех друзей и не пришёл»


# ---------- Настройки мойки (админ) ----------

def get_settings(db: Session, admin: User) -> CarWash:
    return db.get(CarWash, admin.wash_id)


def update_settings(db: Session, admin: User, data: WashSettingsUpdate) -> CarWash:
    wash = db.get(CarWash, admin.wash_id)
    changes = data.model_dump(exclude_unset=True)
    open_t, close_t = changes.get("open_time", wash.open_time), changes.get("close_time", wash.close_time)
    if open_t >= close_t:
        raise HTTPException(400, "Время закрытия должно быть позже открытия")
    for key, value in changes.items():
        setattr(wash, key, value)
    if wash.booking_enabled and not wash.public_token:
        wash.public_token = secrets.token_urlsafe(9)
    db.commit()
    return wash


def new_public_link(db: Session, admin: User) -> CarWash:
    """Новая ссылка записи (старая перестанет работать — например, если её разослали не туда)."""
    wash = db.get(CarWash, admin.wash_id)
    wash.public_token = secrets.token_urlsafe(9)
    db.commit()
    return wash


def qr_svg(text: str) -> bytes:
    out = io.BytesIO()
    segno.make(text, error="m").save(out, kind="svg", scale=6, border=2, dark="#0F2A3F")
    return out.getvalue()


# ---------- Публичная часть (без входа) ----------

def public_wash(db: Session, token: str) -> CarWash:
    wash = db.scalar(select(CarWash).where(CarWash.public_token == token)) if token else None
    if wash is None or not wash.is_active or not wash.booking_enabled:
        raise HTTPException(404, "Онлайн-запись на эту мойку сейчас недоступна")
    return wash


def public_info(db: Session, token: str) -> dict:
    wash = public_wash(db, token)
    services = db.scalars(select(Service).where(Service.wash_id == wash.id, Service.is_active)
                          .order_by(Service.price)).all()
    return {"name": wash.name, "address": wash.address, "phone": wash.phone,
            "open_time": wash.open_time, "close_time": wash.close_time, "slot_minutes": wash.slot_minutes,
            "days_ahead": DAYS_AHEAD,
            "services": [{"id": s.id, "name": s.name, "price": s.price, "kind": s.kind,
                          "duration_minutes": s.duration_minutes} for s in services]}


def _slot_times(wash: CarWash, day: date) -> list[datetime]:
    open_t = datetime.combine(day, time.fromisoformat(wash.open_time))
    close_t = datetime.combine(day, time.fromisoformat(wash.close_time))
    step = timedelta(minutes=wash.slot_minutes)
    slots, t = [], open_t
    while t + step <= close_t:
        slots.append(t)
        t += step
    return slots


def _parse_slot(wash: CarWash, day_s: str, time_s: str) -> datetime:
    try:
        day = date.fromisoformat(day_s)
        starts = datetime.combine(day, time.fromisoformat(time_s))
    except ValueError:
        raise HTTPException(422, "Неверная дата или время")
    now = clock.now()
    if starts <= now:
        raise HTTPException(400, "Это время уже прошло")
    if day > now.date() + timedelta(days=DAYS_AHEAD):
        raise HTTPException(400, f"Записаться можно не дальше чем на {DAYS_AHEAD} дней вперёд")
    if starts not in _slot_times(wash, day):
        raise HTTPException(400, "Такого времени нет в расписании мойки")
    return starts


def bookable_wash(db: Session, wash_id: int) -> CarWash:
    """Мойка, на которую можно записаться из кабинета клиента."""
    wash = db.get(CarWash, wash_id)
    if wash is None or not wash.is_active or not wash.booking_enabled:
        raise HTTPException(404, "Запись на эту мойку сейчас недоступна")
    if not wash.public_token:
        wash.public_token = secrets.token_urlsafe(9)
        db.commit()
    return wash


def free_slots(db: Session, token: str, day_s: str) -> list[dict]:
    return slots_for(db, public_wash(db, token), day_s)


def slots_for(db: Session, wash: CarWash, day_s: str) -> list[dict]:
    try:
        day = date.fromisoformat(day_s)
    except ValueError:
        raise HTTPException(422, "Неверная дата")
    busy = dict(db.execute(
        select(Booking.starts_at, func.count(Booking.id))
        .where(Booking.wash_id == wash.id, Booking.status != "cancelled",
               Booking.starts_at >= datetime.combine(day, time.min),
               Booking.starts_at < datetime.combine(day + timedelta(days=1), time.min))
        .group_by(Booking.starts_at)).all())
    now = clock.now()
    return [{"time": t.strftime("%H:%M"), "free": max(wash.boxes - busy.get(t, 0), 0)}
            for t in _slot_times(wash, day) if t > now]


def _take_slot(db: Session, wash: CarWash, starts: datetime, booking: Booking) -> None:
    """Занимаем свободный бокс в слоте. Если кто-то успел раньше — база не даст, пробуем следующий."""
    for _ in range(wash.boxes + 1):
        taken = set(db.scalars(select(Booking.slot_no).where(
            Booking.wash_id == wash.id, Booking.starts_at == starts, Booking.status != "cancelled",
            Booking.id != (booking.id or 0))))
        free = [n for n in range(1, wash.boxes + 1) if n not in taken]
        if not free:
            raise HTTPException(409, "На это время мест уже нет — выберите другое")
        booking.starts_at, booking.slot_no = starts, free[0]
        db.add(booking)
        try:
            db.commit()
            return
        except IntegrityError:
            db.rollback()  # одновременная запись в тот же бокс — пробуем снова
    raise HTTPException(409, "На это время мест уже нет — выберите другое")


def create_booking(db: Session, token: str, data: BookingIn) -> Booking:
    return book_at(db, public_wash(db, token), data)


def book_at(db: Session, wash: CarWash, data: BookingIn, client_id: int | None = None) -> Booking:
    """Запись на мойку: с публичной страницы (client_id=None) или из кабинета клиента."""
    starts = _parse_slot(wash, data.day, data.time)
    phone = customers_service.norm_phone(data.phone)
    active = db.scalar(select(func.count(Booking.id)).where(
        Booking.wash_id == wash.id, Booking.phone == phone, Booking.status == "booked",
        Booking.starts_at > clock.now()))
    if active >= MAX_ACTIVE_PER_PHONE:
        raise HTTPException(429, "На этот телефон уже есть записи — отмените лишнюю или позвоните на мойку")
    services = db.scalars(select(Service).where(Service.wash_id == wash.id, Service.is_active,
                                                Service.id.in_(data.service_ids))).all()
    if len(services) != len(set(data.service_ids)):
        raise HTTPException(400, "Некоторые услуги недоступны — обновите страницу")
    customer = customers_service.find_or_create_customer(db, wash.id, data.name, phone, consent=data.consent)
    booking = Booking(wash_id=wash.id, token=secrets.token_urlsafe(16), client_id=client_id,
                      customer_id=customer.id if customer else None,
                      customer_name=data.name.strip(), phone=phone, car_number=data.car_number.strip().upper(),
                      service_ids=",".join(str(s.id) for s in services),
                      services_text=", ".join(s.name for s in services), estimate=sum(s.price for s in services))
    if data.car_number.strip() and customer is not None:
        vehicle = customers_service.find_or_create_vehicle(db, wash.id, data.car_number)
        if vehicle.customer_id is None:
            vehicle.customer_id = customer.id
    db.commit()  # клиента сохраняем отдельно: откат при занятом боксе его не затронет
    _take_slot(db, wash, starts, booking)
    return booking


def _by_token(db: Session, token: str) -> Booking:
    booking = db.scalar(select(Booking).where(Booking.token == token))
    if booking is None:
        raise HTTPException(404, "Запись не найдена")
    return booking


def public_booking(db: Session, token: str) -> dict:
    booking = _by_token(db, token)
    wash = db.get(CarWash, booking.wash_id)
    return {"token": booking.token, "status": booking.status, "starts_at": booking.starts_at,
            "services_text": booking.services_text, "estimate": booking.estimate, "car_number": booking.car_number,
            "customer_name": booking.customer_name, "wash_name": wash.name, "wash_address": wash.address,
            "wash_phone": wash.phone, "wash_token": wash.public_token,
            "can_change": booking.status == "booked" and booking.starts_at > clock.now()}


def cancel_booking(db: Session, token: str) -> dict:
    booking = _by_token(db, token)
    if booking.status != "booked":
        raise HTTPException(400, "Эту запись уже нельзя отменить")
    booking.status = "cancelled"
    db.commit()
    return public_booking(db, token)


def move_booking(db: Session, token: str, data: MoveBookingIn) -> dict:
    booking = _by_token(db, token)
    if booking.status != "booked" or booking.starts_at <= clock.now():
        raise HTTPException(400, "Эту запись уже нельзя перенести")
    wash = public_wash(db, db.get(CarWash, booking.wash_id).public_token)
    _take_slot(db, wash, _parse_slot(wash, data.day, data.time), booking)
    return public_booking(db, token)


# ---------- Админ: записи на день ----------

def list_bookings(db: Session, admin: User, day_s: str | None) -> list[Booking]:
    day = date.fromisoformat(day_s) if day_s else clock.today()
    return list(db.scalars(select(Booking).where(
        Booking.wash_id == admin.wash_id,
        Booking.starts_at >= datetime.combine(day, time.min),
        Booking.starts_at < datetime.combine(day + timedelta(days=1), time.min),
    ).order_by(Booking.starts_at, Booking.slot_no)))


def set_booking_status(db: Session, admin: User, booking_id: int, status: str) -> Booking:
    booking = db.scalar(select(Booking).where(Booking.id == booking_id, Booking.wash_id == admin.wash_id))
    if booking is None:
        raise HTTPException(404, "Запись не найдена")
    if status == "booked" and booking.status == "cancelled":
        wash = db.get(CarWash, admin.wash_id)
        booking.status = "booked"
        _take_slot(db, wash, booking.starts_at, booking)  # вернуть можно, только если место ещё свободно
        return booking
    booking.status = status
    db.commit()
    return booking
