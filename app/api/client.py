"""Личный кабинет клиента (не сотрудника): /api/client/..."""
from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, Field

from app.auth.dependencies import DB, CurrentClient
from app.schemas.auth import TokenOut
from app.schemas.orders import MoveBookingIn
from app.services import client_portal

router = APIRouter(prefix="/client", tags=["Кабинет клиента"])


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    phone: str = Field(min_length=7, max_length=30)
    password: str = Field(min_length=6, max_length=128)
    consent: bool = False  # согласие на сообщения об акциях


class LoginIn(BaseModel):
    phone: str = Field(min_length=5, max_length=30)
    password: str = Field(min_length=1, max_length=128)


class ClientBookingIn(BaseModel):
    wash_id: int
    day: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    service_ids: list[int] = Field(min_length=1, max_length=10)
    car_number: str = Field(default="", max_length=20)


@router.post("/register", response_model=TokenOut, status_code=201)
def register(data: RegisterIn, db: DB):
    """Регистрация клиента: имя, телефон (логин), пароль."""
    return TokenOut(access_token=client_portal.register(db, data.name, data.phone, data.password, data.consent))


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, db: DB, request: Request):
    ip = request.client.host if request.client else ""
    return TokenOut(access_token=client_portal.login(db, data.phone, data.password, ip))


@router.get("/me")
def me(client: CurrentClient):
    return client_portal.me(client)


@router.get("/washes")
def washes(client: CurrentClient, db: DB):
    """Мойки, на которые можно записаться."""
    return client_portal.list_washes(db)


@router.get("/washes/{wash_id}")
def wash(wash_id: int, client: CurrentClient, db: DB):
    """Услуги и цены мойки."""
    return client_portal.wash_detail(db, wash_id)


@router.get("/washes/{wash_id}/slots")
def slots(wash_id: int, client: CurrentClient, db: DB, day: str = Query(pattern=r"^\d{4}-\d{2}-\d{2}$")):
    return client_portal.slots(db, wash_id, day)


@router.post("/bookings", status_code=201)
def book(data: ClientBookingIn, client: CurrentClient, db: DB):
    """Записаться: мойка, услуги, день и время."""
    return client_portal.book(db, client, data.wash_id, data.day, data.time, data.service_ids, data.car_number)


@router.get("/bookings")
def my_bookings(client: CurrentClient, db: DB):
    return client_portal.my_bookings(db, client)


@router.post("/bookings/{booking_id}/cancel")
def cancel(booking_id: int, client: CurrentClient, db: DB):
    return client_portal.cancel(db, client, booking_id)


@router.post("/bookings/{booking_id}/move")
def move(booking_id: int, data: MoveBookingIn, client: CurrentClient, db: DB):
    return client_portal.move(db, client, booking_id, data)


@router.get("/orders")
def my_orders(client: CurrentClient, db: DB):
    """Мои заказы во всех мойках: статус и ссылка на электронный чек."""
    return client_portal.my_orders(db, client)
