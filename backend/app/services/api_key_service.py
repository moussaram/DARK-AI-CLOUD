import uuid
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, AuthenticationError, NotFoundError
from app.core.permissions import DEFAULT_KEY_SCOPES
from app.core.security import API_KEY_PREFIX, generate_api_key, hash_token
from app.core.time import as_utc, utcnow
from app.database.models import ApiKey, User
from app.services import audit_service

MAX_ACTIVE_KEYS_PER_USER = 20
_LAST_USED_GRANULARITY = timedelta(minutes=1)



def create_key(db: Session, user: User, name: str) -> tuple[ApiKey, str]:
    active = db.scalars(select(ApiKey.id).where(ApiKey.user_id == user.id, ApiKey.revoked_at.is_(None))).all()
    if len(active) >= MAX_ACTIVE_KEYS_PER_USER:
        raise AppError(f"Limite de {MAX_ACTIVE_KEYS_PER_USER} clés actives atteinte.", code="key_limit_reached")
    raw, prefix, key_hash = generate_api_key()
    key = ApiKey(user_id=user.id, name=name, prefix=prefix, key_hash=key_hash, scopes=list(DEFAULT_KEY_SCOPES))
    db.add(key)
    db.flush()
    audit_service.record(db, "api_key.create", actor_id=user.id, target_type="api_key", target_id=str(key.id))
    db.commit()
    return key, raw


def list_keys(db: Session, user: User) -> list[ApiKey]:
    return list(db.scalars(select(ApiKey).where(ApiKey.user_id == user.id).order_by(ApiKey.created_at.desc())))


def revoke_key(db: Session, user: User, key_id: uuid.UUID) -> None:
    key = db.scalar(select(ApiKey).where(ApiKey.id == key_id, ApiKey.user_id == user.id))
    if key is None:
        raise NotFoundError("Clé API introuvable.")
    if key.revoked_at is None:
        key.revoked_at = utcnow()
        audit_service.record(db, "api_key.revoke", actor_id=user.id, target_type="api_key", target_id=str(key.id))
        db.commit()


def revoke_all_keys(db: Session, user_id: uuid.UUID) -> None:
    db.execute(update(ApiKey).where(ApiKey.user_id == user_id, ApiKey.revoked_at.is_(None)).values(revoked_at=utcnow()))


def authenticate_key(db: Session, raw_key: str) -> tuple[ApiKey, User]:
    """Valide une clé API présentée par un client. Message d'erreur identique quelle que soit la cause."""
    invalid = AuthenticationError("Clé API invalide.", code="invalid_api_key")
    if not raw_key.startswith(API_KEY_PREFIX) or len(raw_key) > 128:
        raise invalid
    key = db.scalar(select(ApiKey).where(ApiKey.key_hash == hash_token(raw_key)))
    if key is None or key.revoked_at is not None:
        raise invalid
    if key.expires_at is not None and as_utc(key.expires_at) <= utcnow():
        raise invalid
    user = db.get(User, key.user_id)
    if user is None or not user.is_active:
        raise invalid
    now = utcnow()
    if key.last_used_at is None or now - as_utc(key.last_used_at) > _LAST_USED_GRANULARITY:
        key.last_used_at = now
        db.commit()
    return key, user
