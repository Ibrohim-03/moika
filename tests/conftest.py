"""Общие настройки тестов.

Тесты работают на ОТДЕЛЬНОЙ временной базе (не moika.db) и без ИИ (GROQ_API_KEY пустой).
Переменные окружения ставим ДО импорта приложения: они важнее файла .env."""
import os
import tempfile
from pathlib import Path

import pytest

_tmp = Path(tempfile.mkdtemp(prefix="moika_tests_"))
os.environ.update(
    DATABASE_URL=f"sqlite:///{(_tmp / 'test.db').as_posix()}",
    JWT_SECRET_KEY="test-secret-key-only-for-automatic-tests-1234567890",
    GROQ_API_KEY="",
    BACKUP_KEEP="0",
    LOGIN_MAX_FAILS="5",
)

from fastapi.testclient import TestClient  # noqa: E402

from app.auth.security import hash_password  # noqa: E402
from app.db.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import CarWash, Service, User  # noqa: E402

PASSWORD = "secret123"
_HASH = hash_password(PASSWORD)  # хешируем один раз — Argon2 медленный специально


@pytest.fixture(autouse=True)
def fresh_db():
    """Перед каждым тестом — пустая база."""
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture
def client():
    # Без «with»: lifespan (бэкап и обновление рабочей базы) в тестах не нужен
    return TestClient(app)


def make_wash(name: str = "Мойка А", prefix: str = "a") -> dict:
    """Мойка с админом, двумя мойщиками (60% и 50%) и двумя услугами (50 и 100 сом.)."""
    with SessionLocal() as db:
        wash = CarWash(name=name)
        db.add(wash)
        db.flush()
        admin = User(wash_id=wash.id, username=f"{prefix}_admin", hashed_password=_HASH,
                     full_name=f"Админ {prefix}", role="admin", percent=0)
        w1 = User(wash_id=wash.id, username=f"{prefix}_w1", hashed_password=_HASH,
                  full_name=f"Мойщик Один {prefix}", role="washer", percent=60)
        w2 = User(wash_id=wash.id, username=f"{prefix}_w2", hashed_password=_HASH,
                  full_name=f"Мойщик Два {prefix}", role="washer", percent=50)
        s1 = Service(wash_id=wash.id, name="Легковая", price=50)
        s2 = Service(wash_id=wash.id, name="Комплекс", price=100, kind="foam")
        db.add_all([admin, w1, w2, s1, s2])
        db.commit()
        return {"wash": wash.id, "admin": admin.username, "w1": w1.id, "w2": w2.id,
                "w1_login": w1.username, "s50": s1.id, "s100": s2.id}


def make_superadmin(username: str = "boss") -> str:
    with SessionLocal() as db:
        db.add(User(wash_id=None, username=username, hashed_password=_HASH,
                    full_name="Суперадмин", role="superadmin", percent=0))
        db.commit()
    return username


def login(client: TestClient, username: str, password: str = PASSWORD) -> dict:
    r = client.post("/api/auth/login", data={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def add_car(client, h, washer_id, service_id, **extra):
    r = client.post("/api/records", json={"washer_id": washer_id, "service_id": service_id, **extra}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def close_shift(client, h, cash_actual=None):
    if cash_actual is None:
        cash_actual = max(client.get("/api/cash", headers=h).json()["expected"], 0)
    r = client.post("/api/shifts/close", json={"cash_actual": cash_actual}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()
