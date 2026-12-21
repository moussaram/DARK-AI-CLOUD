import pytest
from pydantic import ValidationError

from app.api.routes import health
from app.core.config import Settings


def test_liveness_does_not_need_services(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
    assert r.headers["X-Request-ID"].startswith("req_")


def test_ready_ok(client, monkeypatch):
    monkeypatch.setattr(health, "check_database", lambda: True)
    monkeypatch.setattr(health, "check_redis", lambda: True)
    r = client.get("/health/ready")
    assert r.status_code == 200
    assert r.json()["checks"] == {"database": "ok", "redis": "ok"}


def test_ready_degraded_when_a_service_is_down(client, monkeypatch):
    monkeypatch.setattr(health, "check_database", lambda: True)
    monkeypatch.setattr(health, "check_redis", lambda: False)
    r = client.get("/health/ready")
    assert r.status_code == 503
    assert r.json() == {"status": "degraded", "checks": {"database": "ok", "redis": "down"}}


def test_unknown_route_uses_normalized_error(client):
    r = client.get("/nope")
    assert r.status_code == 404
    err = r.json()["error"]
    assert err["code"] == "http_404"
    assert err["request_id"] == r.headers["X-Request-ID"]


def test_production_requires_real_secret():
    with pytest.raises(ValidationError):
        Settings(app_env="production", secret_key="change-me-in-development-only")
    with pytest.raises(ValidationError):
        Settings(app_env="production", secret_key="trop-court")
    assert Settings(app_env="production", secret_key="x" * 40).is_production


def test_cors_origins_parsing():
    s = Settings(cors_origins="http://a.com, http://b.com ,")
    assert s.cors_origin_list == ["http://a.com", "http://b.com"]
