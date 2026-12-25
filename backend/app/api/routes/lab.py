"""DARK AI CLOUD LAB : conversations privées et envoi de messages au vrai routeur d'inférence (session, pas de clé API)."""
from collections.abc import Callable

from fastapi import APIRouter, Depends, Request
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from app.api.dependencies import get_current_user, get_engine_factory, get_session_maker
from app.api.routes.chat import IdemHeader
from app.core.config import get_settings
from app.core.rate_limit import RateLimitBackend, enforce, get_rate_limit_backend
from app.database.models import LabConversation, LabMessage, User
from app.database.session import get_db
from app.schemas.lab import (ConversationCreate, ConversationDetailOut, ConversationOut, LabMessageOut, LabModelOut,
                             MessageIn)
from app.services import lab_service as svc

router = APIRouter(prefix="/api/v1/lab", tags=["laboratoire"])
OUT = dict(response_model_by_alias=True)


def _conv(c: LabConversation) -> dict:
    return {"id": str(c.id), "title": c.title, "model": c.model_slug, "created_at": c.created_at, "updated_at": c.updated_at}


def message_out(m: LabMessage) -> dict:
    return {"id": str(m.id), "role": m.role, "content": m.content, "task": m.task, "model": m.model_slug,
            "provider": m.provider_slug, "status": m.status, "duration_ms": m.duration_ms,
            "prompt_tokens": m.prompt_tokens, "completion_tokens": m.completion_tokens, "usage_estimated": m.usage_estimated,
            "cost_micro": m.cost_micro, "error_code": m.error_code, "error_message": m.error_message, "created_at": m.created_at}


@router.get("/models", response_model=list[LabModelOut], **OUT)
def models(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.lab_models(db)


@router.get("/conversations", response_model=list[ConversationOut], **OUT)
def list_conversations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(LabConversation).where(LabConversation.user_id == user.id)
                      .order_by(LabConversation.updated_at.desc()).limit(100))
    return [_conv(c) for c in rows]


@router.post("/conversations", response_model=ConversationOut, status_code=201, **OUT)
def create_conversation(body: ConversationCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conv = svc.create_conversation(db, user, body.model)
    db.commit()
    return _conv(conv)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailOut, **OUT)
def get_conversation(conversation_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conv = svc.get_conversation(db, user, conversation_id)
    return {**_conv(conv), "messages": [message_out(m) for m in svc.messages_of(db, conv)]}


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conv = svc.get_conversation(db, user, conversation_id)
    db.execute(delete(LabMessage).where(LabMessage.conversation_id == conv.id))
    db.delete(conv)
    db.commit()


@router.delete("/conversations/{conversation_id}/messages", status_code=204)
def clear_conversation(conversation_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conv = svc.get_conversation(db, user, conversation_id)
    db.execute(delete(LabMessage).where(LabMessage.conversation_id == conv.id))
    db.commit()


@router.post("/conversations/{conversation_id}/messages", response_model=LabMessageOut, **OUT)
async def send_message(conversation_id: str, body: MessageIn, request: Request, user: User = Depends(get_current_user),
                       db: Session = Depends(get_db), engines: Callable = Depends(get_engine_factory),
                       maker: sessionmaker = Depends(get_session_maker),
                       backend: RateLimitBackend = Depends(get_rate_limit_backend), idempotency_key: str | None = IdemHeader):
    # Limites appliquées côté serveur : le navigateur ne peut pas les contourner.
    enforce(backend, f"lab:{user.id}", get_settings().api_default_rate_limit_per_minute, 60)
    conv = svc.get_conversation(db, user, conversation_id)
    msg = await svc.send_message(db, user, conv, content=body.content, model_slug=body.model, task_key=body.task,
                                 language=body.language, temperature=body.temperature, max_tokens=body.max_tokens,
                                 request=request, engines=engines, maker=maker, idem=idempotency_key)
    return message_out(msg)


@router.get("/history", response_model=list[LabMessageOut], **OUT)
def history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Historique des tests : les 50 dernières réponses (ou erreurs) de l'utilisateur, avec modèle, fournisseur, durée, coût."""
    rows = db.scalars(select(LabMessage).join(LabConversation, LabConversation.id == LabMessage.conversation_id)
                      .where(LabConversation.user_id == user.id, LabMessage.role == "assistant")
                      .order_by(LabMessage.created_at.desc()).limit(50))
    return [message_out(m) for m in rows]
