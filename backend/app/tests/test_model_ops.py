import asyncio

import httpx

from app.core.config import Settings
from app.engines.base import EngineError, GenerationParams
from app.engines.code.ollama import OllamaEngine
from app.tests.test_model_manager import OLLAMA_MODEL, act, admin, create, engine, fake_hardware  # noqa: F401


def ready(admin, engine):
    create(admin)
    act(admin, "dark-code-01", "download")
    return act(admin, "dark-code-01", "deploy")


def test_real_inference_test_is_recorded_not_simulated(admin, engine):
    assert ready(admin, engine).json()["model"]["deploy"] == "deployed"
    before = len(engine.calls)
    r = act(admin, "dark-code-01", "test")
    assert r.status_code == 200 and "réussi" in r.json()["message"]
    assert len(engine.calls) == before + 1  # un vrai appel au moteur a eu lieu
    last = r.json()["model"]["lastTest"]
    assert last["ok"] is True and last["output"] == "def f(): pass" and last["latencyMs"] is not None
    assert last["promptTokens"] == 12 and last["completionTokens"] == 5
    assert admin.get("/api/v1/admin/model-manager").json()[0]["lastTest"]["ok"] is True  # persisté


def test_failed_inference_test_is_recorded_with_error(admin, engine):
    ready(admin, engine)
    engine.error = EngineError("Le moteur d'inférence a mis trop de temps à répondre.")
    r = act(admin, "dark-code-01", "test")
    last = r.json()["model"]["lastTest"]
    assert last["ok"] is False and "trop de temps" in last["error"] and "échoué" in r.json()["message"]


def test_test_requires_installed_model(admin, engine):
    create(admin)
    r = act(admin, "dark-code-01", "test")
    assert r.status_code in (400, 409, 422) and "installé" in r.json()["error"]["message"]


def test_restart_unloads_then_redeploys(admin, engine):
    ready(admin, engine)
    r = act(admin, "dark-code-01", "restart")
    assert r.status_code == 200 and r.json()["model"]["deploy"] == "deployed"
    assert engine.unloaded == ["qwen2.5-coder:1.5b"]


def test_logs_and_resources_are_admin_data(admin, engine):
    ready(admin, engine)
    act(admin, "dark-code-01", "test")
    logs = admin.get("/api/v1/admin/model-manager/dark-code-01/logs").json()
    actions = {e["action"] for e in logs["events"]}
    assert {"model.deploy", "model.test"} <= actions and logs["downloads"][0]["status"] == "completed"
    res = admin.get("/api/v1/admin/model-manager/dark-code-01/resources").json()
    assert res["loadedModels"][0]["sizeBytes"] == 2_000_000_000 and res["backendHost"]["cpuCores"] == 8


def test_download_refused_on_render_for_hf_weights(admin, engine, monkeypatch):
    from app.tests.test_model_manager import HF_MODEL

    monkeypatch.setenv("RENDER", "true")
    create(admin, HF_MODEL)
    checks = act(admin, "dark-hf-01", "verify").json()["checks"]
    assert any(c["name"] == "Hébergement" and c["status"] == "fail" for c in checks)


def test_ollama_on_render_without_remote_server_is_refused(admin, engine, monkeypatch):
    monkeypatch.setenv("RENDER", "true")
    create(admin)
    checks = act(admin, "dark-code-01", "verify").json()["checks"]
    assert any(c["name"] == "Serveur d'inférence" and c["status"] == "fail" for c in checks)


def test_engine_sends_bearer_token_to_remote_server_only_when_configured():
    seen = []

    def handler(request: httpx.Request):
        seen.append(request.headers.get("authorization"))
        return httpx.Response(200, json={"message": {"content": "ok"}, "done": True, "prompt_eval_count": 1, "eval_count": 1})

    with_token = OllamaEngine("https://gpu.example.com", httpx.MockTransport(handler), auth_token="s3cret")
    without = OllamaEngine("https://gpu.example.com", httpx.MockTransport(handler))
    from app.engines.base import ChatMessage

    asyncio.run(with_token.chat("m", [ChatMessage("user", "x")], GenerationParams()))
    asyncio.run(without.chat("m", [ChatMessage("user", "x")], GenerationParams()))
    assert seen == ["Bearer s3cret", None]


def test_production_refuses_plain_http_remote_engine():
    base = dict(_env_file=None, app_env="production", secret_key="x" * 40,
                database_url="postgresql://u:p@db.example.com/d")
    try:
        Settings(**base, ollama_base_url="http://203.0.113.5:11434")
    except ValueError as exc:
        assert "https" in str(exc)
    else:
        raise AssertionError("http:// distant accepté en production")
    Settings(**base, ollama_base_url="https://gpu.example.com")
    Settings(**base, ollama_base_url="http://ollama:11434")  # service Docker interne
