from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import LoginAttempt, User


def get_user_by_username(db: Session, username: str) -> User | None:
    return db.scalar(select(User).where(User.username == username))


def count_failed_logins(db: Session, username: str, since: datetime) -> int:
    stmt = select(func.count(LoginAttempt.id)).where(
        LoginAttempt.username == username, LoginAttempt.created_at >= since
    )
    return db.scalar(stmt)


def add_failed_login(db: Session, username: str, ip: str) -> None:
    db.add(LoginAttempt(username=username, ip=ip))
    db.commit()


def clear_failed_logins(db: Session, username: str, before: datetime | None = None) -> None:
    """Удачный вход — счётчик сбрасываем. before — заодно чистим старые записи всех логинов."""
    stmt = delete(LoginAttempt).where(LoginAttempt.username == username)
    if before is not None:
        stmt = delete(LoginAttempt).where((LoginAttempt.username == username) | (LoginAttempt.created_at < before))
    db.execute(stmt)
    db.commit()
