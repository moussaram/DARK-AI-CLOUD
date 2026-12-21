import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.dependencies import get_engine_factory
from app.core.permissions import Scope
from app.core.money import to_micro
from app.database.models import ApiKey, Model, PricingRule, User
from app.engines.base import EngineError, EngineUnavailableError, Usage
from app.services import model_registry as svc
from app.tests.conftest import ORIGIN, register
from app.tests.fakes import FakeEngine, factory_for

BODY = {"model": "dark-code-01", "messages": [{"role": "user", "content": "Écris f"}]}


@pytest.fixture
def engine(app):
    fake = FakeEngine()
    app.dependency_overrides[get_engine_factory] = lambda: factory_for(fake)
    return fake


def make_model(db, slug="dark-code-01", status="available", public=True, category="code", engine_key="ollama",
               repo="qwen2.5-coder:7b", priced=True):
    svc.sync_engines(db)
    model = Model(slug=slug, name=slug, category=category, engine_key=engine_key, status=status, is_public=public,
                  source_provider="ollama", source_repo=repo, license_name="Apache-2.0", license_commercial_use="yes")
    db.add(model)
    db.flush()
    if priced:
        db.add(PricingRule(model_id=model.id, input_per_1k_micro=to_micro("0.1"), output_per_1k_micro=to_micro("0.3")))
    db.commit()


@pytest.fixture
def key(client, db):
    from app.services import billing_service

    register(client)
    billing_service.credit(db, db.scalar(select(User)).id, to_micro(100), idempotency_key="seed", description="seed")
    db.commit()
    return client.post("/api/v1/keys", json={"name": "k"}).json()["secret"]


@pytest.fixture
def gw(app):
    return TestClient(app, raise_server_exceptions=False)


def auth(key):
    return {"Authorization": f"Bearer {key}"}


def sse_events(response):
    return [line[6:] for line in response.text.splitlines() if line.startswith("data: ")]


# ---------- chat non-streaming ----------

def test_chat_completion_openai_format(db, engine, key, gw):
    make_model(db)
    r = gw.post("/v1/chat/completions", json=BODY, headers=auth(key))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["object"] == "chat.completion" and body["id"].startswith("chatcmpl-")
    assert body["model"] == "dark-code-01"
    assert body["choices"][0]["message"] == {"role": "assistant", "content": "def f(): pass"}
    assert body["choices"][0]["finish_reason"] == "stop"
    assert body["usage"] == {"prompt_tokens": 12, "completion_tokens": 5, "total_tokens": 17}
    assert r.headers["X-Request-ID"].startswith("req_")
    assert engine.calls[0]["model"] == "qwen2.5-coder:7b"  # le tag Ollama, pas le slug public


def test_unknown_params_ignored_and_params_forwarded(db, engine, key, gw):
    make_model(db)
    r = gw.post("/v1/chat/completions", headers=auth(key),
                json={**BODY, "temperature": 0.2, "max_tokens": 50, "stop": "END", "user": "x", "n": 1})
    assert r.status_code == 200
    params = engine.calls[0]["params"]
    assert (params.temperature, params.max_tokens, params.stop) == (0.2, 50, ["END"])


def test_usage_is_null_when_engine_does_not_report(db, engine, key, gw):
    make_model(db)
    engine.usage = Usage(None, None)
    assert gw.post("/v1/chat/completions", json=BODY, headers=auth(key)).json()["usage"] is None


def test_text_completion(db, engine, key, gw):
    make_model(db)
    r = gw.post("/v1/completions", json={"model": "dark-code-01", "prompt": "def f"}, headers=auth(key))
    assert r.status_code == 200
    assert r.json()["object"] == "text_completion" and r.json()["choices"][0] == {
        "index": 0, "text": "print(1)", "finish_reason": "length"}


# ---------- streaming ----------

def test_chat_streaming_sse(db, engine, key, gw):
    make_model(db)
    r = gw.post("/v1/chat/completions", json={**BODY, "stream": True}, headers=auth(key))
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    events = sse_events(r)
    assert events[-1] == "[DONE]"
    frames = [json.loads(e) for e in events[:-1]]
    assert frames[0]["choices"][0]["delta"] == {"role": "assistant"}
    assert "".join(f["choices"][0]["delta"].get("content", "") for f in frames) == "def f():"
    assert frames[-1]["choices"][0]["finish_reason"] == "stop"
    assert frames[-1]["usage"]["total_tokens"] == 17
    assert all(f["object"] == "chat.completion.chunk" for f in frames)


def test_completion_streaming(db, engine, key, gw):
    make_model(db)
    r = gw.post("/v1/completions", json={"model": "dark-code-01", "prompt": "x", "stream": True}, headers=auth(key))
    frames = [json.loads(e) for e in sse_events(r)[:-1]]
    assert "".join(f["choices"][0]["text"] for f in frames) == "def f():"


def test_stream_error_before_start_is_http_error(db, engine, key, gw):
    make_model(db)
    engine.error = EngineUnavailableError("Le moteur d'inférence est injoignable.")
    r = gw.post("/v1/chat/completions", json={**BODY, "stream": True}, headers=auth(key))
    assert r.status_code == 503 and r.json()["error"]["code"] == "engine_unavailable"


def test_stream_error_midway_emits_error_event_then_done(db, engine, key, gw):
    make_model(db)
    engine.mid_stream_error = EngineError("coupure")
    events = sse_events(gw.post("/v1/chat/completions", json={**BODY, "stream": True}, headers=auth(key)))
    assert events[-1] == "[DONE]"
    assert json.loads(events[-2])["error"]["code"] == "engine_error"


# ---------- sécurité et erreurs ----------

def test_requires_api_key_not_session_cookie(db, engine, client, key):
    make_model(db)
    assert client.post("/v1/chat/completions", json=BODY).status_code == 401  # cookie de session seul : refusé
    r = TestClient(client.app).post("/v1/chat/completions", json=BODY, headers=auth("dak_live_faux"))
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_api_key"


def test_key_without_inference_scope_is_forbidden(db, engine, key, gw):
    make_model(db)
    stored = db.scalar(select(ApiKey))
    stored.scopes = [Scope.READ_USAGE.value]
    db.commit()
    r = gw.post("/v1/chat/completions", json=BODY, headers=auth(key))
    assert r.status_code == 403 and r.json()["error"]["code"] == "insufficient_scope"


def test_per_key_rate_limit(db, engine, key, gw):
    make_model(db)
    stored = db.scalar(select(ApiKey))
    stored.rate_limit_per_minute = 2
    db.commit()
    codes = [gw.post("/v1/chat/completions", json=BODY, headers=auth(key)).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_model_errors(db, engine, key, gw):
    make_model(db)
    make_model(db, slug="hidden", public=False)
    make_model(db, slug="not-ready", status="registered")
    make_model(db, slug="dark-image-01", category="image", engine_key="comfyui")
    h = auth(key)
    r = gw.post("/v1/chat/completions", json={**BODY, "model": "nope"}, headers=h)
    assert r.status_code == 404 and r.json()["error"]["code"] == "model_not_found"
    assert gw.post("/v1/chat/completions", json={**BODY, "model": "hidden"}, headers=h).status_code == 404
    r = gw.post("/v1/chat/completions", json={**BODY, "model": "not-ready"}, headers=h)
    assert r.status_code == 503 and r.json()["error"]["code"] == "model_unavailable"
    r = gw.post("/v1/chat/completions", json={**BODY, "model": "dark-image-01"}, headers=h)
    assert r.status_code == 400 and r.json()["error"]["code"] == "model_category_mismatch"


def test_engine_down_gives_normalized_503(db, engine, key, gw):
    make_model(db)
    engine.error = EngineUnavailableError("Le moteur d'inférence est injoignable.")
    r = gw.post("/v1/chat/completions", json=BODY, headers=auth(key))
    assert r.status_code == 503
    err = r.json()["error"]
    assert err["code"] == "engine_unavailable" and err["request_id"] == r.headers["X-Request-ID"]


def test_engine_not_integrated(db, engine, key, gw):
    make_model(db, slug="vllm-model", engine_key="vllm")
    r = gw.post("/v1/chat/completions", json={**BODY, "model": "vllm-model"}, headers=auth(key))
    assert r.status_code == 501 and r.json()["error"]["code"] == "engine_not_integrated"


@pytest.mark.parametrize("override", [
    {"messages": []}, {"temperature": 5}, {"max_tokens": 0}, {"messages": [{"role": "root", "content": "x"}]},
    {"stop": ["a", "b", "c", "d", "e"]}, {"model": ""},
])
def test_request_validation(db, engine, key, gw, override):
    make_model(db)
    assert gw.post("/v1/chat/completions", json={**BODY, **override}, headers=auth(key)).status_code == 422


# ---------- administration : état réel des modèles ----------

@pytest.fixture
def admin(client, db):
    register(client, email="admin@example.com")
    db.scalar(select(User)).role = "admin"
    db.commit()
    return client


def test_check_health_promotes_to_available_only_when_really_working(db, engine, admin):
    make_model(db, status="registered")
    r = admin.post("/api/v1/admin/models/dark-code-01/check-health")
    assert r.status_code == 200
    assert r.json() == {"reachable": True, "installed": True, "operational": True, "status": "available",
                        "detail": "Modèle opérationnel."}


def test_check_health_not_installed_stays_registered(db, engine, admin):
    make_model(db, status="registered", repo="autre:1b")
    body = admin.post("/api/v1/admin/models/dark-code-01/check-health").json()
    assert body["installed"] is False and body["operational"] is False and body["status"] == "registered"


def test_check_health_engine_down_marks_available_model_failed(db, engine, admin):
    make_model(db, status="available")
    engine.available = False
    body = admin.post("/api/v1/admin/models/dark-code-01/check-health").json()
    assert body["reachable"] is False and body["status"] == "failed"


def test_check_health_generation_failure_is_not_operational(db, engine, admin):
    make_model(db, status="available")

    async def boom(*a, **k):
        raise EngineError("mémoire insuffisante")

    engine.chat = boom
    body = admin.post("/api/v1/admin/models/dark-code-01/check-health").json()
    assert body["installed"] is True and body["operational"] is False and body["status"] == "failed"


def test_check_health_leaves_stopped_model_alone(db, engine, admin):
    make_model(db, status="stopped")
    assert admin.post("/api/v1/admin/models/dark-code-01/check-health").json()["status"] == "stopped"


def test_infrastructure_engines_and_installed(engine, admin):
    engines = {e["key"]: e for e in admin.get("/api/v1/admin/infrastructure/engines").json()}
    assert engines["ollama"]["status"] == "online" and engines["ollama"]["integrated"] is True
    assert engines["vllm"]["status"] == "not_integrated"
    engine.available = False
    assert admin.get("/api/v1/admin/infrastructure/engines").json()[0]["status"] == "offline"
    engine.available = True
    assert admin.get("/api/v1/admin/engines/ollama/installed").json() == [{"name": "qwen2.5-coder:7b", "sizeBytes": 1000}]


def test_admin_infra_requires_admin(client, engine):
    register(client)
    assert client.get("/api/v1/admin/infrastructure/engines").status_code == 403
    assert client.post("/api/v1/admin/models/x/check-health").status_code == 403
