import logging
import sqlite3
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core import clock
from app.core.config import settings

log = logging.getLogger("moika.db")

DATABASE_URL = settings.DATABASE_URL
IS_SQLITE = DATABASE_URL.startswith("sqlite")

engine = create_engine(
    DATABASE_URL,
    # check_same_thread нужен только SQLite (FastAPI работает в нескольких потоках)
    connect_args={"check_same_thread": False} if IS_SQLITE else {},
    pool_pre_ping=not IS_SQLITE,  # PostgreSQL: проверять соединение перед запросом
)

if IS_SQLITE:
    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_conn, _):
        # SQLite по умолчанию НЕ проверяет внешние ключи — включаем
        dbapi_conn.execute("PRAGMA foreign_keys = ON")


class Base(DeclarativeBase):
    pass


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    with SessionLocal() as db:
        yield db


# Новые колонки в старых таблицах: {таблица: {колонка: SQL-описание}}
NEW_COLUMNS = {
    "car_washes": {
        "is_active": "BOOLEAN NOT NULL DEFAULT 1",
        # Очередь и онлайн-запись
        "address": "VARCHAR(200) NOT NULL DEFAULT ''",
        "phone": "VARCHAR(30) NOT NULL DEFAULT ''",
        "boxes": "INTEGER NOT NULL DEFAULT 2",
        "open_time": "VARCHAR(5) NOT NULL DEFAULT '08:00'",
        "close_time": "VARCHAR(5) NOT NULL DEFAULT '20:00'",
        "slot_minutes": "INTEGER NOT NULL DEFAULT 60",
        "booking_enabled": "BOOLEAN NOT NULL DEFAULT 0",
        "public_token": "VARCHAR(32)",
    },
    "services": {"duration_minutes": "INTEGER NOT NULL DEFAULT 30"},
    "users": {"token_version": "INTEGER NOT NULL DEFAULT 0"},
    # Касса
    "records": {
        "payment": "VARCHAR(10) NOT NULL DEFAULT 'cash'",
        "paid_at": "DATETIME",
        "paid_method": "VARCHAR(10)",
        "paid_shift_id": "INTEGER REFERENCES shifts (id)",
        "client_key": "VARCHAR(64)",
        # Заказы: строка заказа
        "order_id": "INTEGER REFERENCES orders (id)",
        "list_price": "INTEGER",
        "is_cancelled": "BOOLEAN NOT NULL DEFAULT 0",
    },
    "shifts": {
        "opening_cash": "INTEGER NOT NULL DEFAULT 0",
        "cash_expected": "INTEGER",
        "cash_actual": "INTEGER",
        "closed_by_id": "INTEGER REFERENCES users (id)",
    },
    "expenses": {"from_cash": "BOOLEAN NOT NULL DEFAULT 1"},
    # Личный кабинет клиента
    "bookings": {"client_id": "INTEGER REFERENCES client_accounts (id)"},
}


def upgrade_sqlite():
    """Обновляет старую базу SQLite под новый код (для PostgreSQL — Alembic, см. README).
    1) добавляет новые колонки (NEW_COLUMNS), если их ещё нет;
    2) у суперадмина нет мойки — wash_id может быть пустым."""
    if not IS_SQLITE:
        return
    with engine.connect() as conn:
        # Перестройка таблицы users требует выключенных внешних ключей (PRAGMA работает только вне транзакции)
        conn.exec_driver_sql("PRAGMA foreign_keys = OFF")
        for table, columns in NEW_COLUMNS.items():
            existing = {row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info({table})")}
            if not existing:
                continue  # таблицы ещё нет — её создаст create_all
            for name, ddl in columns.items():
                if name not in existing:
                    conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")

        users = {row[1]: row for row in conn.exec_driver_sql("PRAGMA table_info(users)")}
        if users and users["wash_id"][3] == 1:  # 3 = notnull
            # SQLite не умеет убирать NOT NULL — создаём таблицу заново и копируем данные
            sql = conn.exec_driver_sql("SELECT sql FROM sqlite_master WHERE name = 'users'").scalar()
            sql = sql.replace("CREATE TABLE users", "CREATE TABLE users_new", 1)
            sql = sql.replace("wash_id INTEGER NOT NULL", "wash_id INTEGER", 1)
            conn.exec_driver_sql(sql)
            conn.exec_driver_sql("INSERT INTO users_new SELECT * FROM users")
            conn.exec_driver_sql("DROP TABLE users")
            conn.exec_driver_sql("ALTER TABLE users_new RENAME TO users")
            conn.exec_driver_sql("CREATE UNIQUE INDEX ix_users_username ON users (username)")
        conn.commit()
        conn.exec_driver_sql("PRAGMA foreign_keys = ON")


def ensure_indexes():
    """create_all создаёт только новые таблицы. Индексы для уже существующих таблиц досоздаём здесь."""
    for table in Base.metadata.sorted_tables:
        for index in table.indexes:
            try:
                index.create(bind=engine, checkfirst=True)
            except (IntegrityError, OperationalError) as e:
                # Например, в старой базе уже две открытые смены — индекс «одна открытая смена» не создать
                log.warning("Не удалось создать индекс %s: %s", index.name, e)


def backup_sqlite() -> Path | None:
    """Копия файла SQLite в папку backups/ при каждом запуске. Храним последние BACKUP_KEEP копий.
    Используется «живое» копирование SQLite — безопасно даже во время работы."""
    if not IS_SQLITE or settings.BACKUP_KEEP <= 0:
        return None
    db_path = Path(engine.url.database or "")
    if not db_path.is_file() or db_path.stat().st_size == 0:
        return None
    folder = Path(settings.BACKUP_DIR)
    folder.mkdir(exist_ok=True)
    target = folder / f"moika_{clock.now():%Y%m%d_%H%M%S}.db"
    src, dst = sqlite3.connect(db_path), sqlite3.connect(target)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    for old in sorted(folder.glob("moika_*.db"))[:-settings.BACKUP_KEEP]:
        old.unlink()
    return target
