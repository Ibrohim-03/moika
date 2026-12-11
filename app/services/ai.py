"""ИИ-помощник владельца (Groq): проверка смены и ответы на вопросы.

Главное правило: цифры всегда считает база данных. ИИ получает готовые факты
(или сам запрашивает их через инструменты) и только объясняет их человеческим языком."""
import json
import logging
import time as time_module
from datetime import date, datetime, time, timedelta

from types import SimpleNamespace

import groq
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import settings
from app.db.database import SessionLocal
from app.models import AiReview, CarWash, Shift, User
from app.repositories import ai as ai_repo
from app.repositories import prices as prices_repo
from app.repositories import reports as reports_repo
from app.repositories import shifts as shifts_repo
from app.repositories import washers as washers_repo
from app.schemas.ai import ChatTurn
from app.services import cash as cash_service
from app.services import customers as customers_service
from app.services import orders as orders_service
from app.services import reports as reports_service

log = logging.getLogger("moika.ai")

WEEKDAYS = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]
PAY = {"cash": "наличные", "transfer": "перевод", "debt": "в долг"}
MAX_TOOL_ROUNDS = 8  # сколько раз подряд ИИ может запросить данные в одном ответе


def is_enabled() -> bool:
    return bool(settings.GROQ_API_KEY)


def _client() -> groq.Groq:
    if not is_enabled():
        raise HTTPException(503, "ИИ не подключён: впишите GROQ_API_KEY в файл .env и перезапустите сервер")
    return groq.Groq(api_key=settings.GROQ_API_KEY, timeout=120.0, max_retries=1)


def _model_options() -> dict:
    """Настройки «размышления» зависят от модели: рассуждения скрываем, в ответ идёт только итог."""
    model = settings.AI_MODEL
    if model.startswith("openai/gpt-oss"):
        return {"reasoning_effort": "medium"}
    if model.startswith("qwen/"):
        return {"reasoning_format": "hidden"}
    return {}


def _api_error(e: Exception) -> HTTPException:
    """Ошибки Groq API → понятный текст для админа."""
    if isinstance(e, groq.AuthenticationError):
        return HTTPException(503, "Неверный ключ GROQ_API_KEY")
    if isinstance(e, groq.PermissionDeniedError):
        return HTTPException(503, "У ключа нет доступа к модели ИИ")
    if isinstance(e, groq.NotFoundError):
        return HTTPException(503, f"Модель {settings.AI_MODEL} не найдена — проверьте AI_MODEL в .env")
    if isinstance(e, groq.RateLimitError):
        return HTTPException(429, "Лимит запросов к ИИ исчерпан — попробуйте через минуту")
    if isinstance(e, groq.APIConnectionError):
        return HTTPException(503, "Нет связи с сервером ИИ — проверьте интернет")
    if isinstance(e, groq.APIStatusError):
        log.error("Groq API error %s: %s", e.status_code, e.message)
        return HTTPException(502, "Сервер ИИ ответил ошибкой — попробуйте ещё раз")
    return HTTPException(500, "Ошибка ИИ")


def _complete(client: groq.Groq, **params):
    """Один запрос к модели с понятными ошибками.
    Бесплатный Groq ограничивает токены в минуту: если упёрлись в лимит ненадолго — ждём и повторяем."""
    waited = 0.0
    while True:
        try:
            return client.chat.completions.create(model=settings.AI_MODEL, temperature=0.2, **_model_options(), **params)
        except groq.RateLimitError as e:
            wait = _retry_after(e)
            if waited + wait > 45:  # ждём не больше ~45 секунд на один вопрос
                raise _api_error(e) from e
            time_module.sleep(wait)
            waited += wait
        except groq.APIError as e:
            raise _api_error(e) from e


def _retry_after(e: "groq.RateLimitError") -> float:
    """Сколько секунд ждать перед повтором (Groq пишет это в заголовке retry-after)."""
    try:
        return float(e.response.headers.get("retry-after", "5")) + 0.5
    except (TypeError, ValueError):
        return 5.0


def _cash_result(diff: int | None) -> str:
    """Итог сверки словами — чтобы ИИ не путал знак (минус = недостача)."""
    if diff is None:
        return "касса не пересчитана"
    if diff < 0:
        return f"НЕДОСТАЧА {-diff} сом."
    if diff > 0:
        return f"излишек {diff} сом. (денег больше, чем по расчёту)"
    return "касса сошлась"


def _dump(data) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _wash_name(db: Session, wash_id: int) -> str:
    wash = db.get(CarWash, wash_id)
    return wash.name if wash else "мойка"


# =====================================================================
# №2. Проверка смены: факты считает база, ИИ объясняет
# =====================================================================

REVIEW_SYSTEM = """Ты — помощник владельца автомойки. Ты проверяешь закрытую смену и ищешь признаки воровства или ошибок учёта: недостачу в кассе, удалённые записи о машинах (особенно оплаченные наличными), заметно меньше машин, чем обычно в этот день недели, необычно большие расходы из кассы, повторяющиеся недостачи у одного админа.

Правила:
- Опирайся только на факты из JSON. Не придумывай цифры, причины и события, которых там нет.
- Если для сравнения мало данных (меньше 3 смен или значение null), так и скажи и не называй это «необычным».
- Падение машин само по себе не доказывает воровство (погода, праздник) — предлагай проверить, а не обвиняй.
- Деньги — в сомони, пиши «сом.».
- Пиши только по-русски, просто, для владельца, который не разбирается в учёте. Без Markdown.

Формат ответа (строго):
Первая строка: «РИСК: низкий», «РИСК: средний» или «РИСК: высокий».
Дальше 1–5 пунктов, каждый с новой строки, начинается с 🔴, 🟡 или 🟢: что заметил (с цифрами из фактов) и что проверить.
Если всё в порядке — один пункт с 🟢."""


def shift_facts(db: Session, wash_id: int, shift: Shift) -> dict:
    """Считает факты о смене для ИИ. Всё — обычными SQL-запросами, без ИИ."""
    report = reports_service.shift_report(db, wash_id, shift)
    cash = report.cash
    end = shift.closed_at or clock.now()
    t = report.totals

    # Прошлые закрытые смены (до 90) — для сравнения с «обычным»
    history = [
        (s, cars) for s, cars, _ in shifts_repo.list_shifts_with_totals(db, wash_id, limit=90)
        if s.id != shift.id and s.closed_at is not None and s.opened_at < shift.opened_at
    ]
    weekday = shift.opened_at.weekday()
    same_day = [cars for s, cars in history if s.opened_at.weekday() == weekday][:8]
    usual_cars = round(sum(same_day) / len(same_day), 1) if same_day else None
    cars_change = round((t.cars - usual_cars) / usual_cars * 100) if usual_cars else None

    month_ago = shift.opened_at - timedelta(days=30)
    shifts_30 = [s for s, _ in history if s.opened_at >= month_ago]
    deleted_30 = ai_repo.count_events(db, wash_id, "record_deleted", month_ago, shift.opened_at)
    expenses_30 = reports_repo.expenses_sum(db, wash_id, month_ago, shift.opened_at, only_cash=True)

    deleted_now = ai_repo.list_events(db, wash_id, None, None, shift_id=shift.id)

    # Сверки кассы за 7 дней по админам (включая эту смену)
    week_ago = end - timedelta(days=7)
    by_admin: dict[str, dict] = {}
    for s in [shift] + [s for s, _ in history]:
        if not s.closed_at or s.closed_at < week_ago or s.cash_actual is None or s.cash_expected is None:
            continue
        row = by_admin.setdefault(s.closed_by_name or "неизвестно",
                                  {"смен": 0, "недостач": 0, "сумма_недостач": 0, "излишков": 0})
        row["смен"] += 1
        diff = s.cash_actual - s.cash_expected
        if diff < 0:
            row["недостач"] += 1
            row["сумма_недостач"] += -diff
        elif diff > 0:
            row["излишков"] += 1
            row["сумма_излишков"] = row.get("сумма_излишков", 0) + diff

    return {
        "смена": {
            "дата": shift.opened_at.date().isoformat(),
            "день_недели": WEEKDAYS[weekday],
            "открыта": shift.opened_at.strftime("%H:%M"),
            "закрыта": shift.closed_at.strftime("%H:%M") if shift.closed_at else "ещё открыта",
            "закрыл": shift.closed_by_name,
        },
        "машин": t.cars,
        "выручка": t.total,
        "оплата": {"наличными": t.paid_cash, "переводом": t.paid_transfer, "по_QR": t.paid_qr,
                   "ещё_должны": t.paid_debt},
        "касса": {
            "итог_сверки": _cash_result(cash.diff),
            "было_утром": cash.opening_cash,
            "должно_быть_вечером": cash.expected,
            "насчитали": cash.actual,
            "авансы": cash.advances,
            "расходы_из_кассы": cash.expenses,
            "инкассация": cash.collections,
        },
        "сравнение_с_обычным": {
            "машин_обычно_в_этот_день_недели": usual_cars,
            "смен_для_сравнения": len(same_day),
            "отклонение_машин_в_процентах": cars_change,
            "расходы_из_кассы_обычно_за_смену": round(expenses_30 / len(shifts_30)) if shifts_30 else None,
            "удалений_записей_обычно_за_смену": round(deleted_30 / len(shifts_30), 2) if shifts_30 else None,
            "смен_за_30_дней": len(shifts_30),
        },
        "удалённые_записи_в_смене": [
            {"время": e.created_at.strftime("%H:%M"), "что": e.details, "сумма": e.amount, "кто_удалил": e.user.full_name}
            for e in deleted_now
        ],
        "сверки_кассы_за_7_дней_по_админам": by_admin,
        "мойщики_в_смене": [{"имя": w.full_name, "машин": w.cars, "выручка": w.total} for w in report.washers if w.cars],
    }


def _parse_risk(text: str) -> tuple[str, str]:
    """«РИСК: высокий\\n🔴 ...» → ("high", "🔴 ...")"""
    first, _, rest = text.strip().partition("\n")
    head = first.lower()
    if "риск" not in head:
        return "medium", text  # модель нарушила формат — показываем как есть
    risk = "high" if "высок" in head else "low" if "низк" in head else "medium"
    return risk, rest.strip() or text


def review_shift(db: Session, wash_id: int, shift_id: int) -> AiReview:
    """Проверка смены ИИ. Результат сохраняется и виден на странице «ИИ»."""
    shift = shifts_repo.get_shift(db, wash_id, shift_id)
    if shift is None:
        raise HTTPException(404, "Смена не найдена")
    client = _client()
    facts = shift_facts(db, wash_id, shift)
    response = _complete(
        client,
        max_completion_tokens=1500,
        messages=[
            {"role": "system", "content": REVIEW_SYSTEM},
            {"role": "user", "content": f"Мойка «{_wash_name(db, wash_id)}». Факты о смене:\n{_dump(facts)}"},
        ],
    )
    text = (response.choices[0].message.content or "").strip()
    if not text:
        raise HTTPException(502, "ИИ не дал ответа — попробуйте ещё раз")
    risk, body = _parse_risk(text)
    return ai_repo.save_review(db, wash_id, shift.id, risk, body)


def review_shift_background(wash_id: int, shift_id: int) -> None:
    """Запускается в фоне после «Закрыть день» — админ не ждёт ответа ИИ."""
    with SessionLocal() as db:
        try:
            review_shift(db, wash_id, shift_id)
        except HTTPException as e:
            ai_repo.save_review(db, wash_id, shift_id, "error", f"Не удалось проверить смену: {e.detail}")
        except Exception:
            log.exception("AI review failed for shift %s", shift_id)
            db.rollback()
            ai_repo.save_review(db, wash_id, shift_id, "error", "Не удалось проверить смену: внутренняя ошибка")


def list_reviews(db: Session, admin: User) -> list[AiReview]:
    return ai_repo.list_reviews(db, admin.wash_id)


# =====================================================================
# №3. Вопросы владельца: ИИ сам вызывает инструменты (Tool Calling)
# =====================================================================

def _day_range(date_from: str, date_to: str) -> tuple[datetime, datetime]:
    """«2026-11-01», «2026-11-30» → [1 ноября 00:00, 1 декабря 00:00)"""
    start, end = date.fromisoformat(str(date_from)), date.fromisoformat(str(date_to))
    if end < start:
        start, end = end, start
    if (end - start).days > 400:
        raise ValueError("слишком длинный период — максимум 400 дней")
    return datetime.combine(start, time.min), datetime.combine(end + timedelta(days=1), time.min)


def _record_row(r) -> dict:
    row = {
        "когда": r.created_at.strftime("%Y-%m-%d %H:%M"), "заказ": r.order_number, "услуга": r.service_name,
        "цена": r.price, "мойщик": r.washer.full_name, "номер": r.car_number or "нет",
        "оплата": PAY.get(r.payment, r.payment),
    }
    if r.unpaid:
        row["ещё_должны_по_заказу"] = r.unpaid
    return row


def _order_row(o: dict) -> dict:
    return {"заказ": o["number"], "когда": o["created_at"].strftime("%Y-%m-%d %H:%M"), "номер": o["car_number"] or "нет",
            "клиент": o["customer_name"] or "—", "статус": o["status_label"], "сумма": o["total"],
            "оплачено": o["paid"], "долг": max(o["balance"], 0),
            "услуги": ", ".join(f"{i.service_name} ({i.washer_name})" for i in o["items"] if not i.is_cancelled)}


# Описания инструментов для ИИ (формат JSON Schema)
DATES = {
    "date_from": {"type": "string", "description": "Первый день периода, ГГГГ-ММ-ДД"},
    "date_to": {"type": "string", "description": "Последний день периода включительно, ГГГГ-ММ-ДД"},
}
TOOL_SPECS = [
    ("get_report", "Отчёт за период: машины, выручка, средний чек, по каждому мойщику (машины, сумма, доля, авансы, "
                   "к выплате), доля админа, расходы, чистая прибыль, по услугам, по дням, сколько фактически получено "
                   "наличными, переводом и по QR и сколько ещё должны клиенты.",
     DATES, ["date_from", "date_to"]),
    ("compare_periods", "Сравнить два периода (например, этот месяц и прошлый): выручка, машины, средний чек, расходы, "
                        "прибыль, услуги — с изменением в процентах. Изменения уже посчитаны, их не нужно пересчитывать.",
     {"a_from": {"type": "string", "description": "Начало первого (более раннего) периода, ГГГГ-ММ-ДД"},
      "a_to": {"type": "string", "description": "Конец первого периода включительно, ГГГГ-ММ-ДД"},
      "b_from": {"type": "string", "description": "Начало второго периода, ГГГГ-ММ-ДД"},
      "b_to": {"type": "string", "description": "Конец второго периода включительно, ГГГГ-ММ-ДД"}},
     ["a_from", "a_to", "b_from", "b_to"]),
    ("get_customers", "Клиенты мойки: визиты, сумма, средний чек, последний визит, сегмент "
                      "(new — новый, regular — постоянный, occasional — иногда, inactive — пропал).",
     {"segment": {"type": "string", "description": "Фильтр: new, regular, occasional или inactive (необязательно)"},
      "query": {"type": "string", "description": "Поиск по имени, телефону или номеру машины (необязательно)"}}, []),
    ("get_queue", "Очередь прямо сейчас: машины на мойке, статус, сколько ждут, оплата.", {}, []),
    ("get_shifts", "Последние смены: дата, время, машины, выручка, кто закрыл, сверка кассы (должно было быть, насчитали, разница).",
     {"limit": {"type": "integer", "description": "Сколько последних смен (1–60), по умолчанию 14"}}, []),
    ("get_debts", "Неоплаченные заказы (долги клиентов): номер машины, клиент, сумма, оплачено, долг, дата.", {}, []),
    ("get_cash_now", "Касса открытой смены прямо сейчас: сколько наличных должно быть и из чего складывается. null — смена закрыта.", {}, []),
    ("get_washers", "Мойщики: имя, процент (доля мойщика), работает ли сейчас.", {}, []),
    ("get_prices", "Услуги мойки и их цены.", {}, []),
    ("find_cars", "Поиск помытых машин за период (до 100 последних): время, услуга, цена, мойщик, номер, способ оплаты.",
     {**DATES,
      "car_number": {"type": "string", "description": "Номер машины или его часть (необязательно)"},
      "washer_name": {"type": "string", "description": "Имя мойщика или его часть (необязательно)"}},
     ["date_from", "date_to"]),
    ("get_advances_and_expenses", "Авансы мойщикам и расходы мойки за период.", DATES, ["date_from", "date_to"]),
    ("get_deleted_records", "Записи о машинах, которые админ удалил за период: когда, что, сумма, кто удалил.",
     DATES, ["date_from", "date_to"]),
    ("get_shift_reviews", "Последние выводы ИИ-проверки смен: уровень риска и замечания.",
     {"limit": {"type": "integer", "description": "Сколько последних проверок (1–20), по умолчанию 7"}}, []),
]
TOOLS = [
    {"type": "function", "function": {
        "name": name, "description": desc,
        "parameters": {"type": "object", "properties": props, "required": required},
    }}
    for name, desc, props, required in TOOL_SPECS
]


def _tool_handlers(db: Session, wash_id: int) -> dict:
    """Что делает каждый инструмент. Все читают только данные своей мойки (wash_id) и ничего не меняют."""

    owner = SimpleNamespace(wash_id=wash_id)  # сервисам нужен только wash_id

    def _report(start, end):
        rep = reports_service.build_report(db, wash_id, "custom", start, end)
        totals = rep.totals.model_dump()
        totals["средний_чек"] = round(rep.totals.total / rep.totals.cars) if rep.totals.cars else 0
        # Компактно: бесплатный Groq ограничивает токены в минуту
        return {
            "период": f"{start.date()} — {(end - timedelta(days=1)).date()}",
            "итого": totals,
            "мойщики": [{"имя": w.full_name, "процент": w.percent, "машин": w.cars, "выручка": w.total,
                         "доля_мойщика": w.washer_share, "авансы": w.advances, "к_выплате": w.to_pay}
                        for w in rep.washers],
            "услуги": [{"услуга": s.name, "машин": s.cars, "выручка": s.total} for s in rep.services],
            "по_дням": [{"день": d.day, "день_недели": WEEKDAYS[date.fromisoformat(d.day).weekday()],
                         "машин": d.cars, "выручка": d.total} for d in rep.days],
        }

    def get_report(date_from, date_to):
        return _report(*_day_range(date_from, date_to))

    def compare_periods(a_from, a_to, b_from, b_to):
        a, b = _report(*_day_range(a_from, a_to)), _report(*_day_range(b_from, b_to))

        def change(x, y):
            return None if not x else round((y - x) / abs(x) * 100, 1)
        keys = {"машин": "cars", "выручка": "total", "средний_чек": "средний_чек", "расходы": "expenses",
                "прибыль": "profit", "доля_мойщиков": "washer_share"}
        diff = {name: {"было": a["итого"][k], "стало": b["итого"][k], "изменение_%": change(a["итого"][k], b["итого"][k])}
                for name, k in keys.items()}
        services_a = {x["услуга"]: x["выручка"] for x in a["услуги"]}
        services = [{"услуга": x["услуга"], "было": services_a.get(x["услуга"], 0), "стало": x["выручка"],
                     "изменение_%": change(services_a.get(x["услуга"], 0), x["выручка"])} for x in b["услуги"]]
        return {"первый_период": a["период"], "второй_период": b["период"], "сравнение": diff,
                "услуги": services,
                "важно": "Это совпадения во времени, а не доказанные причины. Не утверждай причину без данных."}

    def get_customers(segment="", query=""):
        rows = customers_service.list_customers(db, owner, query or "", segment or "", limit=40)
        return [{"имя": c["name"], "визитов": c["visits"], "сумма": c["total"], "средний_чек": c["avg_check"],
                 "последний_визит": c["last_visit"].strftime("%Y-%m-%d") if c["last_visit"] else None,
                 "сегмент": c["segment_label"], "скидка_%": c["discount_percent"],
                 "машины": ", ".join(v.plate for v in c["vehicles"])} for c in rows]

    def get_queue():
        return [{**_order_row(o), "ждёт_минут": o["wait_minutes"]}
                for o in orders_service.list_orders(db, owner, "active")]

    def get_shifts(limit=14):
        rows = shifts_repo.list_shifts_with_totals(db, wash_id, limit=max(1, min(int(limit), 60)))
        return [{
            "дата": s.opened_at.strftime("%Y-%m-%d"), "день_недели": WEEKDAYS[s.opened_at.weekday()],
            "открыта": s.opened_at.strftime("%H:%M"),
            "закрыта": s.closed_at.strftime("%H:%M") if s.closed_at else "ещё открыта",
            "машин": cars, "выручка": total, "закрыл": s.closed_by_name,
            "касса": _cash_result(None if s.cash_actual is None or s.cash_expected is None
                                  else s.cash_actual - s.cash_expected),
        } for s, cars, total in rows]

    def get_debts():
        return [_order_row(o) for o in orders_service.list_debts(db, owner)]

    def get_cash_now():
        shift = shifts_repo.get_open_shift(db, wash_id)
        return cash_service.cash_summary(db, wash_id, shift).model_dump() if shift else None

    def get_washers():
        return [{"имя": w.full_name, "процент": w.percent, "работает": w.is_active}
                for w in washers_repo.list_washers(db, wash_id)]

    def get_prices():
        return [{"услуга": s.name, "цена": s.price} for s in prices_repo.list_services(db, wash_id)]

    def find_cars(date_from, date_to, car_number="", washer_name=""):
        start, end = _day_range(date_from, date_to)
        rows = ai_repo.find_records(db, wash_id, start, end, car_number or "", "", limit=500)
        if washer_name:  # кириллицу без учёта регистра сравниваем в Python (SQLite так не умеет)
            rows = [r for r in rows if washer_name.casefold() in r.washer.full_name.casefold()]
        return [_record_row(r) for r in rows[:100]]

    def get_advances_and_expenses(date_from, date_to):
        start, end = _day_range(date_from, date_to)
        return {
            "авансы": [{"когда": a.created_at.strftime("%Y-%m-%d %H:%M"), "мойщик": a.washer_name,
                        "сумма": a.amount, "комментарий": a.note} for a in ai_repo.list_advances(db, wash_id, start, end)],
            "расходы": [{"когда": x.created_at.strftime("%Y-%m-%d %H:%M"), "на_что": x.title, "сумма": x.amount,
                         "из_кассы": x.from_cash} for x in ai_repo.list_expenses(db, wash_id, start, end)],
        }

    def get_deleted_records(date_from, date_to):
        start, end = _day_range(date_from, date_to)
        return [{"когда": e.created_at.strftime("%Y-%m-%d %H:%M"), "что": e.details, "сумма": e.amount,
                 "кто_удалил": e.user.full_name} for e in ai_repo.list_events(db, wash_id, start, end)]

    def get_shift_reviews(limit=7):
        return [{"когда": r.created_at.strftime("%Y-%m-%d %H:%M"), "риск": r.risk, "текст": r.text}
                for r in ai_repo.list_reviews(db, wash_id, limit=max(1, min(int(limit), 20)))]

    return {
        "get_report": get_report, "get_shifts": get_shifts, "get_debts": get_debts, "get_cash_now": get_cash_now,
        "get_washers": get_washers, "get_prices": get_prices, "find_cars": find_cars,
        "get_advances_and_expenses": get_advances_and_expenses, "get_deleted_records": get_deleted_records,
        "get_shift_reviews": get_shift_reviews, "compare_periods": compare_periods,
        "get_customers": get_customers, "get_queue": get_queue,
    }


def _run_tool(handlers: dict, name: str, arguments: str) -> str:
    """Выполняет инструмент. Ошибку отдаём ИИ текстом — он поправит запрос сам."""
    handler = handlers.get(name)
    if handler is None:
        return f"Ошибка: нет инструмента {name}"
    try:
        args = json.loads(arguments or "{}") or {}
        return _dump(handler(**args))
    except (ValueError, TypeError) as e:
        return f"Ошибка: {e}. Проверь параметры; даты — в формате ГГГГ-ММ-ДД."


def _chat_system(wash_name: str) -> str:
    today = clock.today()
    return f"""Ты — ИИ-помощник владельца автомойки «{wash_name}» в программе МойкаУчёт.
Сегодня {today.isoformat()}, {WEEKDAYS[today.weekday()]}.

Отвечай коротко и понятно на языке вопроса: спросили по-русски — отвечай по-русски, по-таджикски — по-таджикски (кириллицей).
Правила:
- Все цифры бери только из инструментов. Не придумывай данные; если их нет — так и скажи.
- Деньги — в сомони, пиши «сом.».
- «Эта неделя» — с понедельника по сегодня, «этот месяц» — с 1-го числа по сегодня, если владелец не сказал иначе. В ответе называй период, за который цифры.
- Доля мойщика = цена × его процент; «к выплате» = доля − авансы; прибыль = доля админа − расходы.
- Не используй таблицы, заголовки и жирный шрифт Markdown — ответ показывается в простом окне чата. Можно короткие списки с «•».
- Совпадение во времени — не доказанная причина. Пиши «возможно, связано с…», а не «потому что…».
- Ты только читаешь данные и не можешь ничего изменить в программе."""


def _history_messages(history: list[ChatTurn]) -> list[dict]:
    """Прошлые реплики чата: только текст, строго по очереди user → assistant."""
    messages: list[dict] = []
    for turn in history[-6:]:  # последние 3 вопроса с ответами — экономим токены
        expected = "user" if not messages or messages[-1]["role"] == "assistant" else "assistant"
        if turn.role == expected and turn.text.strip():
            messages.append({"role": turn.role, "content": turn.text})
    if messages and messages[-1]["role"] == "user":
        messages.pop()  # вопрос без ответа — отбрасываем
    return messages


def ask(db: Session, admin: User, question: str, history: list[ChatTurn]) -> str:
    """Владелец спрашивает обычным языком — ИИ сам выбирает инструменты и отвечает.
    Цикл: модель просит данные → мы выполняем инструмент → отдаём результат → ... → готовый ответ."""
    client = _client()
    handlers = _tool_handlers(db, admin.wash_id)
    messages = [{"role": "system", "content": _chat_system(_wash_name(db, admin.wash_id))}]
    messages += _history_messages(history) + [{"role": "user", "content": question.strip()}]

    for _ in range(MAX_TOOL_ROUNDS):
        response = _complete(client, messages=messages, tools=TOOLS, tool_choice="auto", max_completion_tokens=1500)
        message = response.choices[0].message
        if not message.tool_calls:
            answer = (message.content or "").replace("**", "").strip()  # жирный Markdown в чате не нужен
            if not answer:
                raise HTTPException(502, "ИИ не дал ответа — попробуйте ещё раз")
            return answer
        messages.append({
            "role": "assistant",
            "content": message.content or "",
            "tool_calls": [
                {"id": c.id, "type": "function", "function": {"name": c.function.name, "arguments": c.function.arguments}}
                for c in message.tool_calls
            ],
        })
        for call in message.tool_calls:
            messages.append({
                "role": "tool",
                "tool_call_id": call.id,
                "content": _run_tool(handlers, call.function.name, call.function.arguments),
            })
    raise HTTPException(502, "ИИ не справился с вопросом — попробуйте спросить проще")
