import logging

import redis
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.config import get_settings
from app.database.session import get_engine

router = APIRouter(tags=["santé"])
logger = logging.getLogger(__name__)


def check_database() -> bool:
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:  # noqa: BLE001 - tout échec = indisponible
        logger.warning("PostgreSQL indisponible")
        return False


def check_redis() -> bool:
    try:
        client = redis.Redis.from_url(get_settings().redis_url, socket_connect_timeout=2, socket_timeout=2)
        return bool(client.ping())
    except Exception:  # noqa: BLE001
        logger.warning("Redis indisponible")
        return False


@router.get("/", include_in_schema=False)
def root():
    """Page d'accueil de l'API (évite un 404 déroutant à la racine)."""
    return {"service": "DARK AI CLOUD API", "status": "ok", "health": "/health", "ready": "/health/ready"}


@router.get("/health")
def health():
    """Liveness : le processus répond. Ne dépend d'aucun service externe."""
    return {"status": "ok"}


@router.get("/health/ready")
def ready():
    """Readiness : vérifie les dépendances réellement requises (PostgreSQL, Redis)."""
    checks = {"database": check_database(), "redis": check_redis()}
    ok = all(checks.values())
    return JSONResponse(
        status_code=200 if ok else 503,
        content={"status": "ok" if ok else "degraded", "checks": {k: "ok" if v else "down" for k, v in checks.items()}},
    )
