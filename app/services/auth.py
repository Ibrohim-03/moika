from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.auth.security import DUMMY_HASH, create_access_token, verify_password
from app.core import clock
from app.core.config import settings
from app.models import User
from app.repositories import auth as auth_repo
from app.services import audit


def login(db: Session, username: str, password: str, ip: str = "") -> str:
    """Проверяет логин и пароль, возвращает JWT.
    Защита от подбора: после LOGIN_MAX_FAILS неудач логин блокируется на LOGIN_WINDOW_MINUTES минут."""
    username = username.strip()
    window_start = clock.now() - timedelta(minutes=settings.LOGIN_WINDOW_MINUTES)
    if auth_repo.count_failed_logins(db, username, window_start) >= settings.LOGIN_MAX_FAILS:
        raise HTTPException(429, f"Слишком много неудачных попыток. Попробуйте через {settings.LOGIN_WINDOW_MINUTES} минут")

    user = auth_repo.get_user_by_username(db, username)
    # Пароль проверяем всегда (даже если логина нет) — по времени ответа не понять, существует ли логин
    password_ok = verify_password(password, user.hashed_password if user else DUMMY_HASH)
    if user is None or not password_ok:
        auth_repo.add_failed_login(db, username[:60], ip[:64])
        raise HTTPException(401, "Неверный логин или пароль")

    auth_repo.clear_failed_logins(db, username, before=window_start)
    if not user.is_active:
        raise HTTPException(403, "Аккаунт отключён")
    if user.wash is not None and not user.wash.is_active:
        raise HTTPException(403, "Мойка отключена. Свяжитесь с владельцем сервиса")
    return create_access_token(user.id, user.token_version)


def logout_everywhere(db: Session, user: User) -> None:
    """«Выйти на всех устройствах»: все выданные токены этого пользователя перестают работать."""
    user.token_version += 1
    audit.log(db, user, "logout_all", user.full_name)
    db.commit()
