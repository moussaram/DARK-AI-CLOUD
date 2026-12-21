from collections.abc import AsyncIterator, Callable

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.orm import Session, sessionmaker

from app.api.dependencies import get_engine_factory, get_session_maker, require_inference_key
from app.core.config import get_settings
from app.database.session import get_db
from app.engines.base import ChatMessage, GenerationParams, StreamChunk
from app.schemas.openai import ChatCompletionRequest, CompletionRequest
from app.services import generation_service as gen
from app.services import inference_service as billing
from app.services.model_router import resolve

router = APIRouter(prefix="/v1", tags=["API publique"])

CHAT_CATEGORIES = {"code", "text"}
_SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
IdemHeader = Header(default=None, alias="Idempotency-Key", min_length=8, max_length=64)


def _params(body, max_out: int) -> GenerationParams:
    # max_tokens est toujours borné : c'est ce qui permet de réserver un coût maximal avant l'appel.
    return GenerationParams(temperature=body.temperature, top_p=body.top_p, max_tokens=max_out, stop=body.stop)


async def _start(stream: AsyncIterator[StreamChunk]) -> StreamChunk | None:
    """Lit le premier chunk : une erreur de démarrage devient une vraie réponse HTTP (503, 404…)."""
    try:
        return await stream.__anext__()
    except StopAsyncIteration:
        return None


async def _handle(body, request: Request, db: Session, principal, engines: Callable,
                  maker: sessionmaker, idem: str | None, *, chat: bool):
    user, key = principal[1], principal[0]
    target = resolve(db, body.model, CHAT_CATEGORIES, engines)
    max_out = body.max_tokens or get_settings().default_max_tokens
    params = _params(body, max_out)
    if chat:
        messages = [ChatMessage(m.role, m.content) for m in body.messages]
        chars, count = sum(len(m.content) for m in body.messages), len(messages)
    else:
        chars, count = len(body.prompt), 1
    ticket = billing.begin(db, user=user, key=key, target=target, request_id=request.state.request_id,
                           chars_in=chars, messages=count, max_out=max_out, stream=body.stream, idempotency_key=idem)

    if body.stream:
        stream = (target.engine.chat_stream(target.engine_model, messages, params) if chat
                  else target.engine.complete_stream(target.engine_model, body.prompt, params))
        try:
            first = await _start(stream)
        except BaseException as exc:  # noqa: BLE001
            billing.fail(maker, ticket, exc)
            raise

        def on_finish(c: gen.Collected) -> None:
            if c.error is not None and c.chars == 0 and not (c.usage and c.usage.known):
                billing.fail(maker, ticket, c.error)
            elif not c.finished and c.chars == 0:
                billing.fail(maker, ticket, "cancelled")
            else:
                billing.settle(maker, ticket, c.usage, c.chars)

        return StreamingResponse(
            gen.sse_stream(stream, first, model=body.model, chat=chat, request_id=request.state.request_id,
                           on_finish=on_finish),
            media_type="text/event-stream", headers=_SSE_HEADERS)

    call = ((lambda: target.engine.chat(target.engine_model, messages, params)) if chat
            else (lambda: target.engine.complete(target.engine_model, body.prompt, params)))
    result = await billing.run_billed(maker, ticket, call)
    build = gen.chat_response if chat else gen.completion_response
    return JSONResponse(build(body.model, result))


@router.post("/chat/completions")
async def chat_completions(body: ChatCompletionRequest, request: Request, db: Session = Depends(get_db),
                           principal=Depends(require_inference_key), engines: Callable = Depends(get_engine_factory),
                           maker: sessionmaker = Depends(get_session_maker), idempotency_key: str | None = IdemHeader):
    return await _handle(body, request, db, principal, engines, maker, idempotency_key, chat=True)


@router.post("/completions")
async def completions(body: CompletionRequest, request: Request, db: Session = Depends(get_db),
                      principal=Depends(require_inference_key), engines: Callable = Depends(get_engine_factory),
                      maker: sessionmaker = Depends(get_session_maker), idempotency_key: str | None = IdemHeader):
    return await _handle(body, request, db, principal, engines, maker, idempotency_key, chat=False)
