"""Настройки сайта. Берутся из переменных окружения или файла .env."""
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # База данных. По умолчанию — файл SQLite рядом с проектом.
    # Для production — PostgreSQL: postgresql+psycopg://user:password@host:5432/moika
    DATABASE_URL: str = "sqlite:///./moika.db"

    # Часовой пояс мойки: «сегодня», смены и отчёты считаются по нему, где бы ни стоял сервер
    TIMEZONE: str = "Asia/Dushanbe"

    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # неделя — чтобы с телефона не входить каждый день

    # Защита от подбора пароля: столько неудачных входов за LOGIN_WINDOW_MINUTES — и логин блокируется на это время
    LOGIN_MAX_FAILS: int = 5
    LOGIN_WINDOW_MINUTES: int = 15

    # Резервные копии SQLite при каждом запуске (0 — выключено)
    BACKUP_KEEP: int = 10
    BACKUP_DIR: str = "backups"

    # ИИ-помощник (Groq). Пусто — ИИ выключен, остальной сайт работает как обычно
    GROQ_API_KEY: str = ""
    AI_MODEL: str = "openai/gpt-oss-120b"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("DATABASE_URL")
    @classmethod
    def use_psycopg_driver(cls, url: str) -> str:
        """Render и другие хостинги дают адрес вида postgres://… — SQLAlchemy нужен драйвер psycopg."""
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix):]
        return url


settings = Settings()
