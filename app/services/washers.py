from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.auth.security import hash_password
from app.models import User
from app.repositories import auth as auth_repo
from app.repositories import washers as washers_repo
from app.schemas.washers import WasherCreate, WasherUpdate
from app.services import audit

FIELD_NAMES = {"full_name": "имя", "percent": "процент", "phone": "телефон", "is_active": "работает"}


def list_washers(db: Session, admin: User) -> list[User]:
    return washers_repo.list_washers(db, admin.wash_id)


def get_or_404(db: Session, wash_id: int, washer_id: int) -> User:
    washer = washers_repo.get_washer(db, wash_id, washer_id)
    if washer is None:
        raise HTTPException(404, "Мойщик не найден")
    return washer


def create_washer(db: Session, admin: User, data: WasherCreate) -> User:
    if auth_repo.get_user_by_username(db, data.username):
        raise HTTPException(409, "Такой логин уже занят")
    fields = data.model_dump(exclude={"password"})
    fields["hashed_password"] = hash_password(data.password)
    audit.log(db, admin, "washer_added", f"{data.full_name}, процент {data.percent}%")
    return washers_repo.create_washer(db, admin.wash_id, fields)


def update_washer(db: Session, admin: User, washer_id: int, data: WasherUpdate) -> User:
    washer = get_or_404(db, admin.wash_id, washer_id)
    changes = data.model_dump(exclude_unset=True, exclude={"password"})
    # В журнал — только то, что реально поменялось: «процент 60 → 55»
    diff = [f"{FIELD_NAMES.get(k, k)} {getattr(washer, k)} → {v}" for k, v in changes.items() if getattr(washer, k) != v]
    for key, value in changes.items():
        setattr(washer, key, value)
    if data.password:
        washer.hashed_password = hash_password(data.password)
        washer.token_version += 1  # старый пароль больше не открывает ни одно устройство
        diff.append("сменён пароль")
    if diff:
        audit.log(db, admin, "washer_changed", f"{washer.full_name}: {', '.join(diff)}")
    return washers_repo.save(db, washer)
