from collections.abc import AsyncIterator, Callable

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.api.dependencies import get_engine_factory, require_inference_key
from app.database.session import get_db
from app.engines.base import ChatMessage, GenerationParams, StreamChunk
from app.schemas.openai import ChatCompletionRequest, CompletionRequest
from app.services import generation_service as gen
from app.services.model_router import resolve

router = APIRouter(prefix="/v1", tags=["API publique"])

CHAT_CATEGORIES = {"code", "text"}
_SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}


def _params(body) -> GenerationParams:
    return GenerationParams(temperature=body.temperature, top_p=body.top_p, max_tokens=body.max_tokens, stop=body.stop)


async def _start(stream: AsyncIterator[StreamChunk]) -> StreamChunk | None:
    """Lit le premier chunk : une erreur de démarrage devient une vraie réponse HTTP (503, 404…)."""
    try:
        return await stream.__anext__()
    except StopAsyncIteration:
        return None


@router.post("/chat/completions")
async def chat_completions(body: ChatCompletionRequest, request: Request, db: Session = Depends(get_db),
                           _principal=Depends(require_inference_key),
                           engines: Callable = Depends(get_engine_factory)):
    target = resolve(db, body.model, CHAT_CATEGORIES, engines)
    messages = [ChatMessage(m.role, m.content) for m in body.messages]
    params = _params(body)
    if body.stream:
        stream = target.engine.chat_stream(target.engine_model, messages, params)
        first = await _start(stream)
        return StreamingResponse(
            gen.sse_stream(stream, first, model=body.model, chat=True, request_id=request.state.request_id),
            media_type="text/event-stream", headers=_SSE_HEADERS)
    result = await target.engine.chat(target.engine_model, messages, params)
    return JSONResponse(gen.chat_response(body.model, result))


@router.post("/completions")
async def completions(body: CompletionRequest, request: Request, db: Session = Depends(get_db),
                      _principal=Depends(require_inference_key),
                      engines: Callable = Depends(get_engine_factory)):
    target = resolve(db, body.model, CHAT_CATEGORIES, engines)
    params = _params(body)
    if body.stream:
        stream = target.engine.complete_stream(target.engine_model, body.prompt, params)
        first = await _start(stream)
        return StreamingResponse(
            gen.sse_stream(stream, first, model=body.model, chat=False, request_id=request.state.request_id),
            media_type="text/event-stream", headers=_SSE_HEADERS)
    result = await target.engine.complete(target.engine_model, body.prompt, params)
    return JSONResponse(gen.completion_response(body.model, result))
