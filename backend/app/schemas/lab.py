from datetime import datetime

from pydantic import Field

from app.schemas.common import CamelModel


class LabTaskOut(CamelModel):
    key: str
    label: str
    needs_language: bool


class LabProviderOut(CamelModel):
    slug: str | None  # None : moteur par défaut du backend
    name: str
    kind: str


class LabModelOut(CamelModel):
    id: str
    name: str
    category: str
    description: str
    capabilities: list[str]
    status: str
    usable: bool
    unavailable_reason: str | None
    provider: LabProviderOut | None
    tasks: list[LabTaskOut]
    pricing: dict | None
    last_test_ok: bool | None  # dernier test d'inférence réel ; None = jamais testé
    last_test_at: datetime | None


class ConversationCreate(CamelModel):
    model: str = Field(min_length=1, max_length=64)


class ConversationOut(CamelModel):
    id: str
    title: str
    model: str
    created_at: datetime
    updated_at: datetime


class LabMessageOut(CamelModel):
    id: str
    role: str
    content: str
    task: str
    model: str | None
    provider: str | None
    status: str
    duration_ms: int | None
    prompt_tokens: int | None
    completion_tokens: int | None
    usage_estimated: bool
    cost_micro: int | None
    error_code: str | None
    error_message: str | None
    created_at: datetime


class ConversationDetailOut(ConversationOut):
    messages: list[LabMessageOut]


class MessageIn(CamelModel):
    content: str = Field(min_length=1, max_length=8000)
    model: str | None = Field(default=None, max_length=64)  # changer de modèle en cours de conversation
    task: str = Field(default="chat", max_length=24)
    language: str | None = Field(default=None, max_length=24)
    temperature: float = Field(default=0.7, ge=0, le=2)
    max_tokens: int | None = Field(default=None, ge=1, le=4096)


class ModelTestOut(CamelModel):
    model: str
    category: str
    provider: str | None
    task: str
    ok: bool
    duration_ms: int | None
    prompt_tokens: int | None
    completion_tokens: int | None
    output_excerpt: str | None
    error_code: str | None
    error_message: str | None
    created_at: datetime


class DiagnosticOut(CamelModel):
    model: str
    name: str
    category: str
    status: str
    providers: list[str]
    functional: bool  # dernier test réel réussi ET modèle disponible
    misconfigured: bool
    issues: list[str]
    last_test: ModelTestOut | None


class TestAllStatus(CamelModel):
    running: bool
    done: int
    total: int
