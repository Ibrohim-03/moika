from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.security import OAuth2PasswordRequestForm

from app.auth.dependencies import DB, CurrentUser
from app.schemas.auth import MeOut, TokenOut
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["Auth"])

# Регистрации нет: мойки и админов создаёт суперадмин, мойщиков — админ мойки.


@router.post("/login", response_model=TokenOut)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DB, request: Request):
    """Вход. После 5 неудачных попыток за 15 минут логин временно блокируется (429)."""
    ip = request.client.host if request.client else ""
    token = auth_service.login(db, form.username, form.password, ip)
    return TokenOut(access_token=token)


@router.get("/me", response_model=MeOut)
def me(user: CurrentUser):
    return user


@router.post("/logout-all", status_code=204)
def logout_all(user: CurrentUser, db: DB):
    """Выйти на всех устройствах: все токены этого пользователя перестают работать."""
    auth_service.logout_everywhere(db, user)
