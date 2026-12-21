"""Schémas de l'API publique, compatibles avec le format OpenAI (snake_case, champs inconnus ignorés)."""
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

MAX_TOTAL_CHARS = 200_000


def _stop(value):
    if value is None:
        return []
    items = [value] if isinstance(value, str) else list(value)
    if len(items) > 4 or any(not isinstance(s, str) or not s or len(s) > 64 for s in items):
        raise ValueError("stop : 4 chaînes non vides de 64 caractères maximum")
    return items


Stop = Annotated[str | list[str] | None, AfterValidator(_stop)]


class _Base(BaseModel):
    model_config = ConfigDict(extra="ignore")  # compatibilité : les paramètres inconnus sont ignorés

    model: str = Field(min_length=1, max_length=64)
    temperature: float = Field(default=0.7, ge=0, le=2)
    top_p: float | None = Field(default=None, gt=0, le=1)
    max_tokens: int | None = Field(default=None, ge=1, le=8192)
    stop: Stop = Field(default=None, validate_default=True)
    stream: bool = False


class Message(BaseModel):
    model_config = ConfigDict(extra="ignore")
    role: Literal["system", "user", "assistant"]
    content: str = Field(max_length=MAX_TOTAL_CHARS)


class ChatCompletionRequest(_Base):
    messages: list[Message] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def _size(self):
        if sum(len(m.content) for m in self.messages) > MAX_TOTAL_CHARS:
            raise ValueError("conversation trop longue")
        return self


class CompletionRequest(_Base):
    prompt: str = Field(min_length=1, max_length=MAX_TOTAL_CHARS)
