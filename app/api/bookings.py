"""Онлайн-запись: настройки и записи для админа + публичные страницы для клиентов (без входа)."""
from fastapi import APIRouter, Query, Request
from fastapi.responses import Response

from app.auth.dependencies import DB, AdminUser
from app.schemas.orders import (
    BookingIn, BookingOut, BookingStatusIn, MoveBookingIn, PublicOrder, WashSettings, WashSettingsUpdate,
)
from app.services import bookings as bookings_service
from app.services import orders as orders_service

router = APIRouter(tags=["Онлайн-запись"])
public = APIRouter(prefix="/public", tags=["Публичные страницы (без входа)"])


# ---------- Админ ----------

@router.get("/wash/settings", response_model=WashSettings)
def get_settings(admin: AdminUser, db: DB):
    return bookings_service.get_settings(db, admin)


@router.patch("/wash/settings", response_model=WashSettings)
def update_settings(data: WashSettingsUpdate, admin: AdminUser, db: DB):
    """Боксы, часы работы, длина записи, включить онлайн-запись."""
    return bookings_service.update_settings(db, admin, data)


@router.post("/wash/settings/new-link", response_model=WashSettings)
def new_link(admin: AdminUser, db: DB):
    """Новая ссылка записи — старая перестанет работать."""
    return bookings_service.new_public_link(db, admin)


@router.get("/bookings", response_model=list[BookingOut])
def list_bookings(admin: AdminUser, db: DB, day: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")):
    """Записи на день (по умолчанию — сегодня)."""
    return bookings_service.list_bookings(db, admin, day)


@router.post("/bookings/{booking_id}/status", response_model=BookingOut)
def set_booking_status(booking_id: int, data: BookingStatusIn, admin: AdminUser, db: DB):
    """Клиент приехал / не пришёл / отмена."""
    return bookings_service.set_booking_status(db, admin, booking_id, data.status)


# ---------- Публичные страницы ----------

@public.get("/wash/{token}")
def wash_info(token: str, db: DB):
    """Страница записи: название, адрес, услуги и цены."""
    return bookings_service.public_info(db, token)


@public.get("/wash/{token}/slots")
def slots(token: str, db: DB, day: str = Query(pattern=r"^\d{4}-\d{2}-\d{2}$")):
    """Свободное время на день: сколько боксов свободно в каждом слоте."""
    return bookings_service.free_slots(db, token, day)


@public.post("/wash/{token}/bookings", status_code=201)
def create_booking(token: str, data: BookingIn, db: DB):
    booking = bookings_service.create_booking(db, token, data)
    return bookings_service.public_booking(db, booking.token)


@public.get("/wash/{token}/qr.svg")
def wash_qr(token: str, db: DB, request: Request):
    """QR-код со ссылкой на запись — распечатать и повесить на мойке."""
    bookings_service.public_wash(db, token)
    url = str(request.base_url).rstrip("/") + f"/book.html?w={token}"
    return Response(bookings_service.qr_svg(url), media_type="image/svg+xml")


@public.get("/bookings/{token}")
def get_booking(token: str, db: DB):
    return bookings_service.public_booking(db, token)


@public.post("/bookings/{token}/cancel")
def cancel_booking(token: str, db: DB):
    return bookings_service.cancel_booking(db, token)


@public.post("/bookings/{token}/move")
def move_booking(token: str, data: MoveBookingIn, db: DB):
    return bookings_service.move_booking(db, token, data)


@public.get("/orders/{token}", response_model=PublicOrder)
def order_status(token: str, db: DB):
    """Статус машины в очереди и электронный чек — по личной ссылке клиента."""
    return orders_service.public_status(db, token)


@public.get("/orders/{token}/qr.svg")
def order_qr(token: str, db: DB, request: Request):
    orders_service.public_status(db, token)
    url = str(request.base_url).rstrip("/") + f"/status.html?t={token}"
    return Response(bookings_service.qr_svg(url), media_type="image/svg+xml")
