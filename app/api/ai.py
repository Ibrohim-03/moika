from fastapi import APIRouter, File, UploadFile
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from app.auth.dependencies import DB, AdminUser
from app.core.config import settings
from app.schemas.ai import AiReviewOut, AiStatus, AskIn, AskOut
from app.services import ai as ai_service
from app.services import voice as voice_service

router = APIRouter(prefix="/ai", tags=["ИИ-помощник"])


@router.get("/status", response_model=AiStatus)
def status(admin: AdminUser):
    """Подключён ли ИИ (есть ли ключ GROQ_API_KEY)."""
    return AiStatus(enabled=ai_service.is_enabled(), model=settings.AI_MODEL)


@router.get("/reviews", response_model=list[AiReviewOut])
def list_reviews(admin: AdminUser, db: DB):
    """Последние выводы ИИ о сменах."""
    return ai_service.list_reviews(db, admin)


@router.post("/reviews/{shift_id}", response_model=AiReviewOut, status_code=201)
def review_shift(shift_id: int, admin: AdminUser, db: DB):
    """Проверить смену ИИ прямо сейчас (обычно это происходит само после «Закрыть день»)."""
    return ai_service.review_shift(db, admin.wash_id, shift_id)


@router.post("/ask", response_model=AskOut)
def ask(data: AskIn, admin: AdminUser, db: DB):
    """Вопрос о мойке обычным языком (русский или таджикский): «Почему снизилась прибыль?»"""
    return AskOut(answer=ai_service.ask(db, admin, data.question, data.history))


@router.post("/voice")
async def voice(admin: AdminUser, db: DB, audio: UploadFile = File(...)):
    """Голосовая команда → черновик заказа. Ничего не сохраняет: админ проверяет и подтверждает сам."""
    data = await audio.read(voice_service.MAX_AUDIO_BYTES + 1)
    return await run_in_threadpool(voice_service.voice_draft, db, admin, data, audio.filename or "voice.webm")


class VoiceTextIn(BaseModel):
    text: str = Field(min_length=3, max_length=500)


@router.post("/voice-text")
def voice_text(data: VoiceTextIn, admin: AdminUser, db: DB):
    """То же, что голос, но командой текстом (если микрофон недоступен)."""
    return voice_service.text_draft(db, admin, data.text)
