from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, PermissionDeniedError
from app.core.permissions import Scope
from app.engines.factory import get_engine, get_media_engine
from app.workers.runner import get_runner_singleton
from app.core.permissions import Role
from app.core.rate_limit import RateLimitBackend, client_ip, enforce, get_rate_limit_backend
from app.database.models import ApiKey, User
from app.database.session import get_db, get_session_factory
from app.services import api_key_service, auth_service

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def session_token(request: Request) -> str | None:
    return request.cookies.get(get_settings().session_cookie_name)


def verify_origin(request: Request) -> None:
    """Protection CSRF : une requête modifiante authentifiée par cookie doit venir d'une origine autorisée."""
    if request.method not in UNSAFE_METHODS:
        return
    origin = request.headers.get("origin")
    if origin is None or origin not in get_settings().cors_origin_list:
        raise PermissionDeniedError("Origine non autorisée.", code="origin_not_allowed")


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = session_token(request)
    user = auth_service.get_user_for_session(db, token) if token else None
    if user is None:
        raise AuthenticationError("Authentification requise.", code="not_authenticated")
    verify_origin(request)
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != Role.ADMIN.value:
        raise PermissionDeniedError("Accès réservé aux administrateurs.")
    return user


def auth_rate_limit(request: Request, backend: RateLimitBackend = Depends(get_rate_limit_backend)) -> None:
    s = get_settings()
    enforce(backend, f"auth:{request.url.path}:{client_ip(request)}", s.auth_rate_limit, s.auth_rate_window_seconds)


def get_api_key_principal(request: Request, db: Session = Depends(get_db),
                          backend: RateLimitBackend = Depends(get_rate_limit_backend)) -> tuple[ApiKey, User]:
    """Authentification des clients de l'API publique (/v1/*) par clé « Authorization: Bearer dak_live_… »."""
    header = request.headers.get("authorization", "")
    scheme, _, raw = header.partition(" ")
    if scheme.lower() != "bearer" or not raw:
        raise AuthenticationError("Clé API manquante.", code="missing_api_key")
    key, user = api_key_service.authenticate_key(db, raw.strip())
    limit = key.rate_limit_per_minute or get_settings().api_default_rate_limit_per_minute
    enforce(backend, f"key:{key.id}", limit, 60)
    return key, user


def require_inference_key(principal: tuple[ApiKey, User] = Depends(get_api_key_principal)) -> tuple[ApiKey, User]:
    if Scope.INFERENCE.value not in (principal[0].scopes or []):
        raise PermissionDeniedError("Cette clé API n'est pas autorisée à appeler les modèles.", code="insufficient_scope")
    return principal


def get_engine_factory():
    """Injectable : les tests remplacent le moteur réel par un faux."""
    return get_engine


def get_media_engine_factory():
    """Injectable : aucun moteur image/vidéo n'est intégré ; les tests injectent un faux moteur."""
    return get_media_engine


def get_session_maker():
    """Fabrique de sessions pour les règlements de facturation hors cycle de la requête (streaming)."""
    return get_session_factory()


def get_runner():
    """Exécuteur des tâches longues (téléchargements). Remplaçable dans les tests."""
    return get_runner_singleton()
