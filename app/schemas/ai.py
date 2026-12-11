from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AiStatus(BaseModel):
    enabled: bool  # False — нет ключа GROQ_API_KEY
    model: str


class AiReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    shift_id: int
    risk: str  # low / medium / high / error
    text: str
    created_at: datetime


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(max_length=4000)


class AskIn(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    history: list[ChatTurn] = Field(default_factory=list, max_length=20)  # прошлые вопросы и ответы


class AskOut(BaseModel):
    answer: str
