"""Laboratoire. Catégories de tests de ce fichier :
 - « intégration simulée » : routes, base, routeur et facturation réels, MOTEUR d'inférence remplacé par FakeEngine.
   Un succès ici ne prouve PAS qu'un vrai modèle a généré quoi que ce soit.
 - Les tests d'inférence réels se font uniquement avec scripts/pilot_e2e.py contre un vrai serveur."""
import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.dependencies import get_engine_factory
from app.database.models import LabMessage, Model, ModelTest
from app.engines.base import EngineUnavailableError, GenerationResult, Usage
from app.services import lab_service, provider_service
from app.tests.conftest import ORIGIN, register
from app.tests.fakes import FakeEngine, factory_for
from app.tests.test_code_ai import engine, key, make_model  # noqa: F401
from app.tests.test_model_manager import admin  # noqa: F401

LAB = "/api/v1/lab"
ADM = "/api/v1/admin/lab"


def new_conv(client, model="dark-code-01"):
    r = client.post(f"{LAB}/conversations", json={"model": model})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def send(client, cid, content="Écris f", **extra):
    return client.post(f"{LAB}/conversations/{cid}/messages", json={"content": content, **extra})


def test_requires_login(anon_client):
    assert anon_client.get(f"{LAB}/models").status_code == 401
    assert anon_client.get(f"{LAB}/conversations").status_code == 401


def test_models_list_reflects_real_availability_only(client, key, db, engine):
    make_model(db)
    make_model(db, slug="dark-down", status="stopped")
    make_model(db, slug="dark-img", category="image", engine_key="comfyui", repo=None)
    by = {m["id"]: m for m in client.get(f"{LAB}/models").json()}
    assert by["dark-code-01"]["usable"] is True and by["dark-code-01"]["provider"]["slug"] is None
    assert by["dark-code-01"]["lastTestOk"] is None  # jamais testé : pas de coche « fonctionnel »
    assert by["dark-down"]["usable"] is False and "stopped" in by["dark-down"]["unavailableReason"]
    assert by["dark-img"]["tasks"] == [] and by["dark-img"]["usable"] is False


def test_send_message_persists_real_result_and_billing(client, key, db, engine):
    make_model(db)
    cid = new_conv(client)
    r = send(client, cid, task="code_function")
    assert r.status_code == 200, r.text
    m = r.json()
    assert m["role"] == "assistant" and m["content"] == "def f(): pass" and m["status"] == "ok"
    assert m["promptTokens"] == 12 and m["completionTokens"] == 5 and m["costMicro"] and m["durationMs"] is not None
    assert engine.calls and engine.calls[-1]["messages"][0].role == "system"  # la consigne de tâche est bien envoyée
    detail = client.get(f"{LAB}/conversations/{cid}").json()
    assert [x["role"] for x in detail["messages"]] == ["user", "assistant"] and detail["title"] == "Écris f"
    assert client.get(f"{LAB}/history").json()[0]["id"] == m["id"]


def test_conversations_are_private(client, key, db, engine, app):
    make_model(db)
    cid = new_conv(client)
    other = TestClient(app, headers=ORIGIN, raise_server_exceptions=False)
    register(other, email="autre@example.com")
    assert other.get(f"{LAB}/conversations").json() == []
    for call in (lambda: other.get(f"{LAB}/conversations/{cid}"), lambda: send(other, cid),
                 lambda: other.delete(f"{LAB}/conversations/{cid}"),
                 lambda: other.delete(f"{LAB}/conversations/{cid}/messages")):
        assert call().status_code == 404
    assert client.get(f"{LAB}/conversations/{cid}").status_code == 200


def test_error_is_explicit_persisted_and_never_substituted(client, key, db, engine):
    make_model(db)
    make_model(db, slug="dark-code-02", repo="other:1b")
    cid = new_conv(client)
    engine.error = EngineUnavailableError("Le moteur d'inférence est injoignable.")
    r = send(client, cid)
    assert r.status_code == 503
    msgs = client.get(f"{LAB}/conversations/{cid}").json()["messages"]
    assert msgs[-1]["status"] == "error" and msgs[-1]["errorCode"] and msgs[-1]["content"] == ""
    assert {c["model"] for c in engine.calls} <= {"qwen2.5-coder:7b"}  # aucun autre modèle n'a été tenté


def test_unreachable_engine_blocks_before_generation(client, key, db, engine):
    make_model(db)
    cid = new_conv(client)
    engine.available = False
    r = send(client, cid)
    assert r.status_code == 503 and r.json()["error"]["code"] == "provider_unreachable" and not engine.calls


def test_task_compatibility_and_validation(client, key, db, engine):
    make_model(db)
    cid = new_conv(client)
    assert send(client, cid, task="translate").status_code == 400  # tâche texte sur un modèle de code
    assert send(client, cid, task="code_fix", content="").status_code == 422
    assert send(client, cid, content="x" * 8001).status_code == 422
    assert send(client, cid, temperature=5).status_code == 422
    assert client.post(f"{LAB}/conversations", json={"model": "inconnu"}).status_code == 404
    make_model(db, slug="dark-img", category="image", engine_key="comfyui", repo=None)
    assert client.post(f"{LAB}/conversations", json={"model": "dark-img"}).status_code == 400


def test_unavailable_model_is_refused_not_replaced(client, key, db, engine):
    make_model(db)
    make_model(db, slug="dark-code-02", status="stopped", repo="b:1")
    cid = new_conv(client)
    r = send(client, cid, model="dark-code-02")
    assert r.status_code == 503 and r.json()["error"]["code"] == "model_unavailable" and not engine.calls


def test_switch_model_within_conversation(client, key, db, engine):
    make_model(db)
    make_model(db, slug="dark-code-02", repo="other:1b")
    cid = new_conv(client)
    assert send(client, cid, model="dark-code-02").status_code == 200
    assert engine.calls[-1]["model"] == "other:1b"
    assert client.get(f"{LAB}/conversations/{cid}").json()["model"] == "dark-code-02"


def test_insufficient_balance_is_a_real_error(client, db, engine):
    register(client)  # aucun crédit
    make_model(db)
    cid = new_conv(client)
    r = send(client, cid)
    assert r.status_code >= 400 and not engine.calls
    assert client.get(f"{LAB}/conversations/{cid}").json()["messages"][-1]["status"] == "error"


def test_clear_and_delete(client, key, db, engine):
    make_model(db)
    cid = new_conv(client)
    send(client, cid)
    assert client.delete(f"{LAB}/conversations/{cid}/messages").status_code == 204
    assert client.get(f"{LAB}/conversations/{cid}").json()["messages"] == []
    assert client.delete(f"{LAB}/conversations/{cid}").status_code == 204
    assert client.get(f"{LAB}/conversations").json() == []
    assert db.scalar(select(LabMessage)) is None


def test_provider_path_reports_provider_and_does_not_use_default_engine(client, key, db, engine, monkeypatch):
    remote = FakeEngine()
    monkeypatch.setattr(provider_service, "build_engine", lambda p: remote)
    monkeypatch.setattr(provider_service, "_record_error", lambda s, e: None)
    from app.database.models import InferenceProvider, ProviderModel
    make_model(db)
    model = db.scalar(select(Model))
    p = InferenceProvider(slug="pc", name="PC", kind="ollama", base_url="https://x.example.com", enabled=True,
                          last_status="online", config={}, hardware={}, resources={}, errors=[])
    db.add(p)
    db.flush()
    db.add(ProviderModel(provider_id=p.id, model_id=model.id, priority=1))
    db.commit()
    assert {m["id"]: m for m in client.get(f"{LAB}/models").json()}["dark-code-01"]["provider"]["slug"] == "pc"
    r = send(client, new_conv(client))
    assert r.status_code == 200 and r.json()["provider"] == "pc" and remote.calls and not engine.calls


# ---------- administration : tests réels et diagnostics ----------

def test_admin_only(client, key):
    assert client.post(f"{ADM}/models/x/test").status_code == 403
    assert client.get(f"{ADM}/diagnostics").status_code == 403
    assert client.post(f"{ADM}/test-all").status_code == 403


def test_model_test_records_success_and_unlocks_functional(admin, db, engine):
    make_model(db)
    assert {d["model"]: d for d in admin.get(f"{ADM}/diagnostics").json()}["dark-code-01"]["functional"] is False
    r = admin.post(f"{ADM}/models/dark-code-01/test")
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["outputExcerpt"] == "def f(): pass"
    assert engine.calls and db.scalar(select(ModelTest)).ok is True
    assert {d["model"]: d for d in admin.get(f"{ADM}/diagnostics").json()}["dark-code-01"]["functional"] is True


def test_model_test_failure_is_recorded_with_reason(admin, db, engine):
    make_model(db)
    engine.available = False
    r = admin.post(f"{ADM}/models/dark-code-01/test").json()
    assert r["ok"] is False and r["errorCode"] == "provider_unreachable" and not engine.calls
    d = {d["model"]: d for d in admin.get(f"{ADM}/diagnostics").json()}["dark-code-01"]
    assert d["functional"] is False and d["lastTest"]["ok"] is False


def test_image_model_test_never_succeeds_without_engine(admin, db, engine):
    make_model(db, slug="dark-img", category="image", engine_key="comfyui", repo=None)
    r = admin.post(f"{ADM}/models/dark-img/test").json()
    assert r["ok"] is False and r["errorCode"] == "engine_not_integrated"


def test_diagnostics_flag_misconfigured_provider(admin, db, engine):
    from app.database.models import InferenceProvider, ProviderModel
    make_model(db)
    model = db.scalar(select(Model))
    p = InferenceProvider(slug="pc", name="PC", kind="ollama", base_url="https://x.example.com", secret_env="PROVIDER_ABSENT",
                          enabled=False, last_status="unknown", config={}, hardware={}, resources={}, errors=[])
    db.add(p)
    db.flush()
    db.add(ProviderModel(provider_id=p.id, model_id=model.id))
    db.commit()
    d = {d["model"]: d for d in admin.get(f"{ADM}/diagnostics").json()}["dark-code-01"]
    assert d["misconfigured"] is True and any("PROVIDER_ABSENT" in i for i in d["issues"])


def test_global_test_caps_concurrency(db, db_factory, engine):
    for i in range(5):
        make_model(db, slug=f"dark-code-{i}", repo=f"m{i}:1b")
    active = peak = 0

    class Slow(FakeEngine):
        async def chat(self, model, messages, params):
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            await asyncio.sleep(0.05)
            active -= 1
            return GenerationResult("OK", "stop", Usage(1, 1))

    slow = Slow()
    slugs = [f"dark-code-{i}" for i in range(5)]
    asyncio.run(lab_service.run_all(db_factory, factory_for(slow), None, slugs, concurrency=10))
    assert peak <= 3 and lab_service.RUN == {"running": False, "done": 5, "total": 5}
    assert len(list(db.scalars(select(ModelTest)))) == 5
