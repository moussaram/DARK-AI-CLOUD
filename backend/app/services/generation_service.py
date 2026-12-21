"""Construction des réponses OpenAI-compatibles (normales et en streaming SSE)."""
import json
import logging
import time
import uuid
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass

from app.engines.base import EngineError, GenerationResult, StreamChunk, Usage

logger = logging.getLogger(__name__)


@dataclass
class Collected:
    """Ce qui a réellement été produit pendant le flux, pour régler la facturation à la fin (même en cas de coupure)."""

    chars: int = 0
    usage: Usage | None = None
    finished: bool = False
    error: BaseException | None = None


def usage_dict(usage: Usage) -> dict | None:
    if not usage.known:
        return None  # jamais de valeur inventée : le moteur n'a pas fourni les compteurs
    return {"prompt_tokens": usage.prompt_tokens, "completion_tokens": usage.completion_tokens,
            "total_tokens": usage.prompt_tokens + usage.completion_tokens}


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex}"


def chat_response(model: str, result: GenerationResult) -> dict:
    return {
        "id": new_id("chatcmpl"), "object": "chat.completion", "created": int(time.time()), "model": model,
        "choices": [{"index": 0, "message": {"role": "assistant", "content": result.content},
                     "finish_reason": result.finish_reason}],
        "usage": usage_dict(result.usage),
    }


def completion_response(model: str, result: GenerationResult) -> dict:
    return {
        "id": new_id("cmpl"), "object": "text_completion", "created": int(time.time()), "model": model,
        "choices": [{"index": 0, "text": result.content, "finish_reason": result.finish_reason}],
        "usage": usage_dict(result.usage),
    }


def _sse(payload: dict | str) -> str:
    return f"data: {payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)}\n\n"


async def sse_stream(stream: AsyncIterator[StreamChunk], first: StreamChunk | None, *, model: str, chat: bool,
                     request_id: str | None, on_finish: Callable[[Collected], None] | None = None) -> AsyncIterator[str]:
    """Convertit les chunks du moteur en évènements SSE. `first` a déjà été lu (pour traiter les erreurs
    de démarrage comme de vraies erreurs HTTP avant l'envoi des en-têtes)."""
    cid, created = new_id("chatcmpl" if chat else "cmpl"), int(time.time())
    obj = "chat.completion.chunk" if chat else "text_completion"

    def frame(delta: str = "", finish: str | None = None, usage: Usage | None = None, role: bool = False) -> dict:
        if chat:
            d = {"role": "assistant"} if role else ({"content": delta} if delta else {})
            choice = {"index": 0, "delta": d, "finish_reason": finish}
        else:
            choice = {"index": 0, "text": delta, "finish_reason": finish}
        body = {"id": cid, "object": obj, "created": created, "model": model, "choices": [choice]}
        if usage is not None and (u := usage_dict(usage)):
            body["usage"] = u
        return body

    collected = Collected()
    try:
        if chat:
            yield _sse(frame(role=True))
        try:
            pending = [first] if first is not None else []
            async for chunk in _chain(pending, stream):
                if chunk.delta:
                    collected.chars += len(chunk.delta)
                    yield _sse(frame(delta=chunk.delta))
                if chunk.finish_reason:
                    collected.finished, collected.usage = True, chunk.usage
                    yield _sse(frame(finish=chunk.finish_reason, usage=chunk.usage))
        except EngineError as exc:
            collected.error = exc
            yield _sse({"error": {"message": str(exc), "type": "engine_error", "code": exc.code,
                                  "request_id": request_id}})
        except Exception as exc:  # noqa: BLE001
            collected.error = exc
            logger.exception("Erreur pendant le streaming")
            yield _sse({"error": {"message": "Erreur interne du serveur.", "type": "server_error",
                                  "code": "internal_error", "request_id": request_id}})
        yield "data: [DONE]\n\n"
    finally:
        # Exécuté aussi si le client coupe la connexion : la facturation est toujours réglée.
        if on_finish is not None:
            try:
                on_finish(collected)
            except Exception:  # noqa: BLE001
                logger.exception("Échec du règlement de facturation après streaming")


async def _chain(pending: list[StreamChunk], stream: AsyncIterator[StreamChunk]) -> AsyncIterator[StreamChunk]:
    for chunk in pending:
        yield chunk
    async for chunk in stream:
        yield chunk
