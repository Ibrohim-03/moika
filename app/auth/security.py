from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.core.config import settings  # noqa: F401 — settings раньше жил здесь, импорт оставлен для совместимости

password_hash = PasswordHash.recommended()
# Хеш-пустышка: проверяем пароль даже для несуществующего логина, чтобы по времени ответа
# нельзя было узнать, есть ли такой пользователь
DUMMY_HASH = password_hash.hash("not-a-real-password")


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)


def create_access_token(user_id: int, token_version: int = 0, kind: str = "staff") -> str:
    """ver — версия токенов пользователя. Смена пароля или «выйти везде» увеличивает её,
    и все старые токены перестают работать.
    typ — чей токен: staff (суперадмин, админ, мойщик) или client (клиент мойки).
    Токен клиента не откроет страницы сотрудников, и наоборот."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "ver": token_version,
        "typ": kind,
        "iat": now,
        "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str, kind: str = "staff") -> tuple[int, int]:
    """Проверяет подпись, срок и тип токена. Возвращает (id, версия токена).
    Старые токены без typ считаются токенами сотрудников."""
    payload = jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
        options={"require": ["sub", "exp"]},
    )
    if payload.get("typ", "staff") != kind:
        raise jwt.InvalidTokenError("wrong token type")
    return int(payload["sub"]), int(payload.get("ver", 0))
