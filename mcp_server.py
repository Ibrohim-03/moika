"""MCP-сервер МойкаУчёт — доступ к данным мойки для внешних ИИ-ассистентов (Claude Desktop и др.).

Только ЧТЕНИЕ: ассистент может спросить отчёт, долги, очередь, но ничего не может изменить.
Вход — логином и паролем админа мойки (переменные MOIKA_LOGIN / MOIKA_PASSWORD).
Каждый вызов: заново проверяем, что админ и мойка активны и пароль не сменился; лимит вызовов в минуту;
запись в журнал действий мойки («Запрос внешнего ИИ (MCP)»).

Подключение в Claude Desktop (claude_desktop_config.json):
{
  "mcpServers": {
    "moika": {
      "command": "C:\\\\Users\\\\user\\\\Desktop\\\\moika\\\\.venv\\\\Scripts\\\\python.exe",
      "args": ["C:\\\\Users\\\\user\\\\Desktop\\\\moika\\\\mcp_server.py"],
      "env": {"MOIKA_LOGIN": "admin", "MOIKA_PASSWORD": "пароль админа"}
    }
  }
}
"""
import json
import logging
import os
import sys
import time
from collections import deque
from pathlib import Path

# Сайт ищет .env и moika.db относительно папки проекта — переходим в неё, откуда бы нас ни запустили
os.chdir(Path(__file__).resolve().parent)
sys.path.insert(0, str(Path(__file__).resolve().parent))
# stdout занят протоколом MCP — любые логи только в stderr
logging.basicConfig(stream=sys.stderr, level=logging.WARNING)

from mcp.server.mcpserver import MCPServer  # noqa: E402
from mcp.types import ToolAnnotations  # noqa: E402

from app.auth.security import verify_password  # noqa: E402
from app.core import clock  # noqa: E402
from app.db.database import SessionLocal  # noqa: E402
from app.models import User  # noqa: E402
from app.repositories import auth as auth_repo  # noqa: E402
from app.services import ai as ai_service  # noqa: E402
from app.services import audit  # noqa: E402
from app.services import bookings as bookings_service  # noqa: E402

MAX_CALLS_PER_MINUTE = 30
READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
_calls: deque[float] = deque()

server = MCPServer(
    name="moika",
    title="МойкаУчёт",
    instructions="Данные автомойки (только чтение): выручка, прибыль, мойщики, услуги, долги, очередь, клиенты. "
                 "Деньги — в сомони. Даты — ГГГГ-ММ-ДД. Цифры уже посчитаны сайтом — не пересчитывай их.",
)


class AccessDenied(Exception):
    pass


def _admin():
    """Проверка при КАЖДОМ вызове: отключили админа, мойку или сменили пароль — доступ сразу закрыт."""
    login, password = os.getenv("MOIKA_LOGIN", ""), os.getenv("MOIKA_PASSWORD", "")
    with SessionLocal() as db:
        user = auth_repo.get_user_by_username(db, login)
        if user is None or not verify_password(password, user.hashed_password):
            raise AccessDenied("Неверный MOIKA_LOGIN или MOIKA_PASSWORD")
        if user.role != "admin" or not user.is_active or (user.wash and not user.wash.is_active):
            raise AccessDenied("Доступ закрыт: нужен активный админ активной мойки")
        return user.id, user.wash_id


def _rate_limit():
    now = time.monotonic()
    while _calls and now - _calls[0] > 60:
        _calls.popleft()
    if len(_calls) >= MAX_CALLS_PER_MINUTE:
        raise AccessDenied(f"Слишком много запросов: не больше {MAX_CALLS_PER_MINUTE} в минуту")
    _calls.append(now)


def _call(tool: str, run) -> str:
    """Общая обёртка: доступ → лимит → данные своей мойки → запись в журнал."""
    try:
        _rate_limit()
        user_id, wash_id = _admin()
        with SessionLocal() as db:
            result = run(db, wash_id)
            user = db.get(User, user_id)
            audit.log(db, user, "mcp_call", tool)
            db.commit()
        return json.dumps(result, ensure_ascii=False, default=str)
    except AccessDenied as e:
        return f"Ошибка доступа: {e}"
    except (ValueError, TypeError) as e:
        return f"Ошибка: {e}. Даты — в формате ГГГГ-ММ-ДД."


def _tool(db, wash_id, name, **kwargs):
    """Те же проверенные функции, что у встроенного ИИ-аналитика (app/services/ai.py)."""
    return ai_service._tool_handlers(db, wash_id)[name](**kwargs)


@server.tool(description="Отчёт за один день: машины, выручка, мойщики, услуги, оплаты, расходы, прибыль. "
                         "day — ГГГГ-ММ-ДД, пусто — сегодня.", annotations=READ_ONLY)
def get_daily_report(day: str = "") -> str:
    day = day or clock.today().isoformat()
    return _call("get_daily_report", lambda db, w: _tool(db, w, "get_report", date_from=day, date_to=day))


@server.tool(description="Выручка, число машин и средний чек за период.", annotations=READ_ONLY)
def get_revenue(date_from: str, date_to: str) -> str:
    def run(db, w):
        t = _tool(db, w, "get_report", date_from=date_from, date_to=date_to)
        return {"период": t["период"], "машин": t["итого"]["cars"], "выручка": t["итого"]["total"],
                "средний_чек": t["итого"]["средний_чек"], "по_дням": t["по_дням"]}
    return _call("get_revenue", run)


@server.tool(description="Прибыль за период: доля админа, доля мойщиков, расходы, чистая прибыль.", annotations=READ_ONLY)
def get_profit(date_from: str, date_to: str) -> str:
    def run(db, w):
        t = _tool(db, w, "get_report", date_from=date_from, date_to=date_to)["итого"]
        return {k: t[k] for k in ("total", "washer_share", "admin_share", "expenses", "profit")}
    return _call("get_profit", run)


@server.tool(description="Сравнить два периода (выручка, машины, средний чек, расходы, прибыль, услуги) с изменением в %.",
             annotations=READ_ONLY)
def compare_periods(a_from: str, a_to: str, b_from: str, b_to: str) -> str:
    return _call("compare_periods", lambda db, w: _tool(db, w, "compare_periods", a_from=a_from, a_to=a_to,
                                                        b_from=b_from, b_to=b_to))


@server.tool(description="Расходы и авансы мойщикам за период.", annotations=READ_ONLY)
def get_expenses(date_from: str, date_to: str) -> str:
    return _call("get_expenses", lambda db, w: _tool(db, w, "get_advances_and_expenses",
                                                     date_from=date_from, date_to=date_to))


@server.tool(description="Последние смены со сверкой кассы (недостача / излишек) и кто закрыл.", annotations=READ_ONLY)
def get_shift_report(limit: int = 7) -> str:
    return _call("get_shift_report", lambda db, w: _tool(db, w, "get_shifts", limit=limit))


@server.tool(description="Статистика мойщиков за период: машины, выручка, доля, авансы, к выплате.", annotations=READ_ONLY)
def get_employee_statistics(date_from: str, date_to: str) -> str:
    return _call("get_employee_statistics",
                 lambda db, w: _tool(db, w, "get_report", date_from=date_from, date_to=date_to)["мойщики"])


@server.tool(description="Популярные услуги за период: сколько машин и выручки по каждой.", annotations=READ_ONLY)
def get_popular_services(date_from: str, date_to: str) -> str:
    return _call("get_popular_services",
                 lambda db, w: _tool(db, w, "get_report", date_from=date_from, date_to=date_to)["услуги"])


@server.tool(description="Неоплаченные заказы (кто сколько должен).", annotations=READ_ONLY)
def get_debts() -> str:
    return _call("get_debts", lambda db, w: _tool(db, w, "get_debts"))


@server.tool(description="Клиенты: визиты, сумма, средний чек, сегмент (new/regular/occasional/inactive).",
             annotations=READ_ONLY)
def get_customers(segment: str = "") -> str:
    return _call("get_customers", lambda db, w: _tool(db, w, "get_customers", segment=segment))


@server.tool(description="Очередь прямо сейчас: машины на мойке и их статус.", annotations=READ_ONLY)
def get_queue() -> str:
    return _call("get_queue", lambda db, w: _tool(db, w, "get_queue"))


@server.tool(description="Онлайн-записи на день: время, услуги, статус (без телефонов клиентов). day — ГГГГ-ММ-ДД.",
             annotations=READ_ONLY)
def get_booking_statistics(day: str = "") -> str:
    def run(db, w):
        from types import SimpleNamespace
        rows = bookings_service.list_bookings(db, SimpleNamespace(wash_id=w), day or None)
        return [{"время": b.starts_at.strftime("%H:%M"), "услуги": b.services_text, "сумма": b.estimate,
                 "статус": b.status} for b in rows]
    return _call("get_booking_statistics", run)


@server.tool(description="Последние выводы ИИ-проверки смен: риск и замечания (недостачи, удаления, аномалии).",
             annotations=READ_ONLY)
def get_business_insights(limit: int = 7) -> str:
    return _call("get_business_insights", lambda db, w: _tool(db, w, "get_shift_reviews", limit=limit))


if __name__ == "__main__":
    try:
        _admin()
    except AccessDenied as e:
        print(f"МойкаУчёт MCP: {e}", file=sys.stderr)
        sys.exit(1)
    server.run("stdio")
