"""Limitation de débit à fenêtre fixe. Redis en production, mémoire dans les tests."""
import logging
import time
from functools import lru_cache
from typing import Protocol

import redis
from fastapi import Request

from app.core.config import get_settings
from app.core.exceptions import AppError

logger = logging.getLogger(__name__)


class RateLimitBackend(Protocol):
    def hit(self, key: str, window_seconds: int) -> int: ...


class RedisBackend:
    def __init__(self, url: str):
        self._client = redis.Redis.from_url(url, socket_connect_timeout=1, socket_timeout=1)

    def hit(self, key: str, window_seconds: int) -> int:
        bucket = int(time.time() // window_seconds)
        full_key = f"rl:{key}:{bucket}"
        pipe = self._client.pipeline()
        pipe.incr(full_key)
        pipe.expire(full_key, window_seconds)
        count, _ = pipe.execute()
        return int(count)


class MemoryBackend:
    def __init__(self) -> None:
        self.counts: dict[str, int] = {}

    def hit(self, key: str, window_seconds: int) -> int:
        bucket = int(time.time() // window_seconds)
        full_key = f"{key}:{bucket}"
        self.counts[full_key] = self.counts.get(full_key, 0) + 1
        return self.counts[full_key]


class TooManyRequestsError(AppError):
    status_code = 429
    error_type = "rate_limit_error"
    code = "rate_limit_exceeded"


@lru_cache
def get_rate_limit_backend() -> RateLimitBackend:
    return RedisBackend(get_settings().redis_url)


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def enforce(backend: RateLimitBackend, key: str, limit: int, window_seconds: int) -> None:
    try:
        count = backend.hit(key, window_seconds)
    except Exception:  # noqa: BLE001
        # Redis indisponible : on laisse passer (la santé /health/ready signale l'incident).
        logger.warning("Limitation de débit indisponible, requête autorisée")
        return
    if count > limit:
        raise TooManyRequestsError("Trop de tentatives. Réessayez plus tard.")
