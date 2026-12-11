"""Голосовой ввод заказа: «Белая Тойота, комплексная мойка, Фаридун, 80 сомони, наличными».

1) Whisper (Groq) превращает речь в текст;
2) модель достаёт из текста поля в строгом JSON;
3) сервер сверяет всё с прайсом и списком мойщиков (ИИ мог ошибиться) и возвращает ЧЕРНОВИК.
Заказ сохраняет только админ — после проверки черновика."""
import json
import logging

import groq
from fastapi import HTTPException
from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import User
from app.repositories import prices as prices_repo
from app.repositories import washers as washers_repo
from app.services import ai as ai_service

log = logging.getLogger("moika.voice")

WHISPER_MODEL = "whisper-large-v3"
MAX_AUDIO_BYTES = 10 * 1024 * 1024


class _Extracted(BaseModel):
    """Что модель должна вернуть. Всё необязательное: в речи может не быть номера или оплаты.
    Модель пишет null вместо пустых строк — это нормально, превращаем в ""."""
    car_number: str | None = Field(default=None, max_length=20)
    make: str | None = Field(default=None, max_length=40)
    model: str | None = Field(default=None, max_length=40)
    color: str | None = Field(default=None, max_length=30)
    service_ids: list[int] | None = Field(default=None, max_length=10)
    washer_id: int | None = None
    total_price: int | None = Field(default=None, ge=0, le=1000000)
    payment: str | None = None   # cash / transfer / qr / debt
    customer_name: str | None = Field(default=None, max_length=100)
    phone: str | None = Field(default=None, max_length=30)
    comment: str | None = Field(default=None, max_length=300)

    @field_validator("car_number", "make", "model", "color", "customer_name", "phone", "comment", mode="after")
    @classmethod
    def none_to_empty(cls, value: str | None) -> str:
        return (value or "").strip()

    @field_validator("service_ids", mode="after")
    @classmethod
    def none_to_list(cls, value: list[int] | None) -> list[int]:
        return value or []


def _system(services, washers) -> str:
    services_txt = "\n".join(f"- id {s.id}: {s.name} — {s.price} сом." for s in services)
    washers_txt = "\n".join(f"- id {w.id}: {w.full_name}" for w in washers)
    return f"""Ты разбираешь голосовую команду администратора автомойки (русский или таджикский язык) и заполняешь заказ.
Верни ТОЛЬКО JSON-объект с полями:
car_number (госномер, как сказали, например "1234 AB 01"), make (марка латиницей: Toyota, BMW…), model, color (по-русски),
service_ids (список id услуг из прайса ниже), washer_id (id мойщика из списка ниже или null),
total_price (итоговая сумма, если её назвали, иначе null), payment ("cash" — наличными, "transfer" — переводом,
"qr" — по QR, "debt" — в долг, null — не сказали), customer_name, phone, comment (всё остальное важное).

Прайс:
{services_txt}

Мойщики:
{washers_txt}

Правила: выбирай услуги и мойщика только из списков (по смыслу: «комплекс» → «Комплекс: кузов + салон», «Ахмад» → ближайшее имя).
Если не уверен — оставь поле пустым или null, не выдумывай."""


def transcribe(client: groq.Groq, audio: bytes, filename: str, vocabulary: str) -> str:
    try:
        result = client.audio.transcriptions.create(
            model=WHISPER_MODEL, file=(filename, audio), prompt=vocabulary[:800],
            response_format="json", temperature=0.0)
    except groq.APIError as e:
        raise ai_service._api_error(e) from e
    return (result.text or "").strip()


def extract(client: groq.Groq, text: str, services, washers) -> _Extracted:
    response = ai_service._complete(
        client, max_completion_tokens=1500, response_format={"type": "json_object"},
        messages=[{"role": "system", "content": _system(services, washers)},
                  {"role": "user", "content": text}])
    raw = response.choices[0].message.content or "{}"
    try:
        return _Extracted.model_validate(json.loads(raw))
    except (json.JSONDecodeError, ValidationError) as e:
        log.warning("Voice extraction invalid JSON: %s", e)
        raise HTTPException(502, "ИИ не смог разобрать команду — скажите ещё раз или заполните вручную")


def build_draft(text: str, data: _Extracted, services, washers) -> dict:
    """Сверяем ответ модели с базой: чужих id не пропускаем, цену считаем сами."""
    by_service, by_washer = {s.id: s for s in services}, {w.id: w for w in washers}
    warnings = []
    chosen = [by_service[i] for i in dict.fromkeys(data.service_ids) if i in by_service]
    if len(chosen) != len(set(data.service_ids)):
        warnings.append("Часть услуг не найдена в прайсе — проверьте список")
    if not chosen:
        warnings.append("Не понял, какая услуга — выберите вручную")
    washer = by_washer.get(data.washer_id) if data.washer_id else None
    if washer is None:
        warnings.append("Не понял, кто моет — выберите мойщика")
    list_total = sum(s.price for s in chosen)
    discount = 0
    if data.total_price is not None and chosen:
        if data.total_price < list_total:
            discount = list_total - data.total_price
            warnings.append(f"Названа сумма {data.total_price} сом., по прайсу {list_total} — поставил скидку {discount} сом.")
        elif data.total_price > list_total:
            warnings.append(f"Названа сумма {data.total_price} сом. больше прайса ({list_total}) — проверьте услуги")
    payment = data.payment if data.payment in ("cash", "transfer", "qr", "debt") else None
    if payment is None:
        warnings.append("Не сказали, как оплатили — выберите способ")
    return {
        "transcript": text, "car_number": data.car_number.strip().upper(), "make": data.make.strip(),
        "model": data.model.strip(), "color": data.color.strip(),
        "items": [{"service_id": s.id, "service_name": s.name, "price": s.price,
                   "washer_id": washer.id if washer else None, "washer_name": washer.full_name if washer else ""}
                  for s in chosen],
        "list_total": list_total, "discount": discount, "total": list_total - discount, "payment": payment,
        "customer_name": data.customer_name.strip(), "phone": data.phone.strip(), "comment": data.comment.strip(),
        "warnings": warnings,
    }


def voice_draft(db: Session, admin: User, audio: bytes, filename: str) -> dict:
    if not audio:
        raise HTTPException(400, "Пустая запись — нажмите и говорите")
    if len(audio) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Слишком длинная запись — до 10 МБ")
    client = ai_service._client()
    services = prices_repo.list_services(db, admin.wash_id)
    washers = [w for w in washers_repo.list_washers(db, admin.wash_id) if w.is_active]
    # Подсказка Whisper: названия услуг и имена — так он лучше их расслышит
    vocabulary = "Автомойка. Услуги: " + ", ".join(s.name for s in services) + \
                 ". Мойщики: " + ", ".join(w.full_name for w in washers) + ". Сомони, наличными, переводом, QR, в долг."
    text = transcribe(client, audio, filename or "voice.webm", vocabulary)
    if not text:
        raise HTTPException(422, "Не расслышал — скажите ещё раз, ближе к телефону")
    return build_draft(text, extract(client, text, services, washers), services, washers)


def text_draft(db: Session, admin: User, text: str) -> dict:
    """То же без микрофона: команда текстом (и для проверки без звука)."""
    client = ai_service._client()
    services = prices_repo.list_services(db, admin.wash_id)
    washers = [w for w in washers_repo.list_washers(db, admin.wash_id) if w.is_active]
    return build_draft(text, extract(client, text, services, washers), services, washers)


__all__ = ["voice_draft", "text_draft", "build_draft", "settings"]
