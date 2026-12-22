"""Playground du dashboard : même moteur, même facturation que /v1, mais authentifié par la session.

Le navigateur n'a jamais besoin d'une clé API : le cookie de session suffit. La génération est réservée,
facturée et réglée exactement comme pour l'API publique (api_key_id = NULL dans les enregistrements).
"""
from collections.abc import Callable

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session, sessionmaker

from app.api.dependencies import get_current_user, get_engine_factory, get_session_maker
from app.api.routes.chat import IdemHeader, _handle
from app.core.config import get_settings
from app.core.rate_limit import RateLimitBackend, enforce, get_rate_limit_backend
from app.database.models import User
from app.database.session import get_db
from app.schemas.openai import ChatCompletionRequest

router = APIRouter(prefix="/api/v1/playground", tags=["playground"])


@router.post("/chat")
async def playground_chat(body: ChatCompletionRequest, request: Request, db: Session = Depends(get_db),
                          user: User = Depends(get_current_user), engines: Callable = Depends(get_engine_factory),
                          maker: sessionmaker = Depends(get_session_maker),
                          backend: RateLimitBackend = Depends(get_rate_limit_backend),
                          idempotency_key: str | None = IdemHeader):
    enforce(backend, f"playground:{user.id}", get_settings().api_default_rate_limit_per_minute, 60)
    return await _handle(body, request, db, (None, user), engines, maker, idempotency_key, chat=True)
