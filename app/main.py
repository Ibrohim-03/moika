import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app import models  # noqa: F401 — чтобы таблицы попали в Base.metadata
from app.api import (
    advances, ai, audit, auth, bookings, cash, client, customers, expenses, orders, prices, records, reports, shifts,
    washers,
    washes,
)
from app.db.database import Base, SessionLocal, backup_sqlite, engine, ensure_indexes, upgrade_sqlite
from app.services.legacy import migrate_records_to_orders

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("moika")


@asynccontextmanager
async def lifespan(app: FastAPI):
    backup = backup_sqlite()  # сначала копия базы — на случай, если обновление что-то сломает
    if backup:
        log.info("Резервная копия базы: %s", backup)
    upgrade_sqlite()  # старую базу SQLite — под новые поля
    Base.metadata.create_all(bind=engine)
    ensure_indexes()
    migrate_records_to_orders()  # старые машины → заказы с оплатами (один раз)
    yield


app = FastAPI(title="МойкаУчёт", lifespan=lifespan)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    """Базовые заголовки безопасности: сайт нельзя встроить в чужую страницу и т. п."""
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    return response


@app.exception_handler(IntegrityError)
async def integrity_error(request: Request, exc: IntegrityError):
    """Нарушено ограничение базы (например, два одинаковых логина одновременно) — понятный ответ вместо 500."""
    log.warning("IntegrityError on %s %s: %s", request.method, request.url.path, exc.orig)
    return JSONResponse({"detail": "Такие данные уже есть или конфликтуют с другими — обновите страницу"}, status_code=409)


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    """Любая непредвиденная ошибка — в лог, а пользователю JSON (фронтенд ждёт JSON)."""
    log.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse({"detail": "Внутренняя ошибка сервера — попробуйте ещё раз"}, status_code=500)


@app.get("/api/health", tags=["Служебное"])
def health():
    """Для хостинга и мониторинга: сайт работает и база отвечает."""
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
    return {"status": "ok"}


# Все API-маршруты начинаются с /api
app.include_router(auth.router, prefix="/api")
app.include_router(washes.router, prefix="/api")
app.include_router(washers.router, prefix="/api")
app.include_router(prices.router, prefix="/api")
app.include_router(shifts.router, prefix="/api")
app.include_router(records.router, prefix="/api")
app.include_router(advances.router, prefix="/api")
app.include_router(expenses.router, prefix="/api")
app.include_router(reports.router, prefix="/api")
app.include_router(cash.router, prefix="/api")
app.include_router(ai.router, prefix="/api")
app.include_router(audit.router, prefix="/api")
app.include_router(orders.router, prefix="/api")
app.include_router(customers.router, prefix="/api")
app.include_router(bookings.router, prefix="/api")
app.include_router(bookings.public, prefix="/api")
app.include_router(client.router, prefix="/api")

# Фронтенд (index.html + app.js) — подключаем последним
app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
