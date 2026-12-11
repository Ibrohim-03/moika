from typing import Literal

from fastapi import APIRouter, Query

from app.auth.dependencies import DB, AdminUser
from app.schemas.orders import CustomerDetail, CustomerIn, CustomerOut, CustomerUpdate, PlateLookup, VehicleIn, VehicleOut
from app.services import customers as customers_service
from app.services import orders as orders_service

router = APIRouter(prefix="/customers", tags=["Клиенты (CRM)"])


@router.get("", response_model=list[CustomerOut])
def list_customers(admin: AdminUser, db: DB, q: str = Query(default="", max_length=60),
                   segment: Literal["", "new", "regular", "occasional", "inactive"] = ""):
    """Поиск по имени, телефону или номеру машины; фильтр по сегменту."""
    return customers_service.list_customers(db, admin, q, segment)


@router.get("/lookup", response_model=PlateLookup)
def lookup(admin: AdminUser, db: DB, plate: str = Query(min_length=2, max_length=20)):
    """При записи машины: знакомый номер? чей клиент? какая скидка?"""
    return customers_service.lookup_plate(db, admin, plate)


@router.post("", response_model=CustomerOut, status_code=201)
def create_customer(data: CustomerIn, admin: AdminUser, db: DB):
    return customers_service.create_customer(db, admin, data)


@router.get("/{customer_id}", response_model=CustomerDetail)
def get_customer(customer_id: int, admin: AdminUser, db: DB):
    """Карточка: машины, визиты, сумма, средний чек, любимые услуги, история заказов."""
    return customers_service.customer_detail(db, admin, customer_id, orders_service.to_out)


@router.patch("/{customer_id}", response_model=CustomerOut)
def update_customer(customer_id: int, data: CustomerUpdate, admin: AdminUser, db: DB):
    return customers_service.update_customer(db, admin, customer_id, data)


@router.post("/{customer_id}/vehicles", response_model=VehicleOut, status_code=201)
def add_vehicle(customer_id: int, data: VehicleIn, admin: AdminUser, db: DB):
    return customers_service.add_vehicle(db, admin, customer_id, data)


@router.post("/{customer_id}/anonymize", status_code=204)
def anonymize(customer_id: int, admin: AdminUser, db: DB):
    """Клиент попросил удалить его данные: имя, телефон и машины стираются, статистика заказов остаётся."""
    customers_service.anonymize(db, admin, customer_id)
