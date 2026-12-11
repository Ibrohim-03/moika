"""Суперадмин: мойки и их админы."""
from datetime import date, datetime, time

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.auth.security import hash_password
from app.core import clock
from app.models import CarWash, User
from app.repositories import auth as auth_repo
from app.repositories import washes as washes_repo
from app.schemas.washes import AdminCreate, AdminOut, AdminUpdate, WashCard, WashCreate, WashUpdate


def _check_username(db: Session, username: str):
    if auth_repo.get_user_by_username(db, username):
        raise HTTPException(409, "Такой логин уже занят")


def list_washes(db: Session) -> list[WashCard]:
    month_start = datetime.combine(clock.today().replace(day=1), time.min)
    washers = washes_repo.washers_count(db)
    totals = washes_repo.totals_since(db, month_start)
    admins: dict[int, list[AdminOut]] = {}
    for a in washes_repo.list_admins(db):
        admins.setdefault(a.wash_id, []).append(AdminOut.model_validate(a))

    cards = []
    for w in washes_repo.list_washes(db):
        cars, total = totals.get(w.id, (0, 0))
        cards.append(WashCard(
            id=w.id, name=w.name, is_active=w.is_active, created_at=w.created_at,
            admins=admins.get(w.id, []), washers=washers.get(w.id, 0),
            month_cars=cars, month_total=total,
        ))
    return cards


def get_or_404(db: Session, wash_id: int) -> CarWash:
    wash = washes_repo.get_wash(db, wash_id)
    if wash is None:
        raise HTTPException(404, "Мойка не найдена")
    return wash


def create_wash(db: Session, data: WashCreate) -> CarWash:
    _check_username(db, data.username)
    return washes_repo.create_wash_with_admin(
        db, data.wash_name, data.admin_full_name, data.username, hash_password(data.password)
    )


def update_wash(db: Session, wash_id: int, data: WashUpdate) -> CarWash:
    wash = get_or_404(db, wash_id)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(wash, key, value)
    return washes_repo.save(db, wash)


def add_admin(db: Session, wash_id: int, data: AdminCreate) -> User:
    get_or_404(db, wash_id)
    _check_username(db, data.username)
    return washes_repo.create_admin(db, wash_id, data.full_name, data.username, hash_password(data.password))


def update_admin(db: Session, admin_id: int, data: AdminUpdate) -> User:
    admin = washes_repo.get_admin(db, admin_id)
    if admin is None:
        raise HTTPException(404, "Админ не найден")
    changes = data.model_dump(exclude_unset=True, exclude={"password"})
    for key, value in changes.items():
        setattr(admin, key, value)
    if data.password:
        admin.hashed_password = hash_password(data.password)
        admin.token_version += 1  # старые входы с прежним паролем больше не работают
    return washes_repo.save(db, admin)
