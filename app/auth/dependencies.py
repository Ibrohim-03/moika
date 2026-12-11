from typing import Annotated

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.auth.security import decode_access_token
from app.db.database import get_db
from app.models import ClientAccount, User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

DB = Annotated[Session, Depends(get_db)]


def get_current_user(token: Annotated[str, Depends(oauth2_scheme)], db: DB) -> User:
    error = HTTPException(
        status_code=401,
        detail="Войдите заново",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        user_id, token_version = decode_access_token(token)
    except (jwt.InvalidTokenError, ValueError, KeyError):
        raise error

    user = db.get(User, user_id)
    # token_version не совпал — пароль сменили или нажали «выйти на всех устройствах»
    if user is None or not user.is_active or user.token_version != token_version:
        raise error
    if user.wash is not None and not user.wash.is_active:
        raise HTTPException(403, "Мойка отключена. Свяжитесь с владельцем сервиса")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


# RBAC: пускаем только админа
def require_admin(user: CurrentUser) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Это может делать только админ")
    return user


AdminUser = Annotated[User, Depends(require_admin)]


# Суперадмин — хозяин сайта: создаёт мойки и их админов
def require_superadmin(user: CurrentUser) -> User:
    if user.role != "superadmin":
        raise HTTPException(403, "Это может делать только суперадмин")
    return user


SuperAdmin = Annotated[User, Depends(require_superadmin)]


# Клиент мойки — отдельный вход (телефон + пароль), отдельный тип токена
def get_current_client(token: Annotated[str, Depends(oauth2_scheme)], db: DB) -> ClientAccount:
    error = HTTPException(status_code=401, detail="Войдите заново", headers={"WWW-Authenticate": "Bearer"})
    try:
        client_id, token_version = decode_access_token(token, kind="client")
    except (jwt.InvalidTokenError, ValueError, KeyError):
        raise error
    client = db.get(ClientAccount, client_id)
    if client is None or client.token_version != token_version:
        raise error
    return client


CurrentClient = Annotated[ClientAccount, Depends(get_current_client)]
