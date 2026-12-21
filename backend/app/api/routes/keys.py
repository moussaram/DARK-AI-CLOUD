import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.models import ApiKey, User
from app.database.session import get_db
from app.schemas.keys import ApiKeyCreateRequest, ApiKeyOut
from app.services import api_key_service

router = APIRouter(prefix="/api/v1/keys", tags=["clés API"])


def _out(key: ApiKey, secret: str | None = None) -> ApiKeyOut:
    return ApiKeyOut(
        id=key.id, name=key.name, prefix=key.prefix, secret=secret, created_at=key.created_at,
        last_used_at=key.last_used_at, status="revoked" if key.revoked_at else "active",
    )


@router.get("", response_model=list[ApiKeyOut], response_model_by_alias=True)
def list_keys(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [_out(k) for k in api_key_service.list_keys(db, user)]


@router.post("", response_model=ApiKeyOut, response_model_by_alias=True, status_code=201)
def create_key(body: ApiKeyCreateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    key, raw = api_key_service.create_key(db, user, body.name)
    return _out(key, secret=raw)  # seule occasion où la clé complète est renvoyée


@router.delete("/{key_id}", status_code=204)
def revoke_key(key_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    api_key_service.revoke_key(db, user, key_id)
    return Response(status_code=204)
