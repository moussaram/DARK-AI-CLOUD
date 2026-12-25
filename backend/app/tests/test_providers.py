import pytest
from sqlalchemy import select

from app.database.models import InferenceProvider, Model
from app.engines.base import ProviderQuotaExceededError
from app.services import provider_service
from app.tests.fakes import FakeEngine
from app.tests.test_code_ai import BODY, auth, engine, gw, key, make_model  # noqa: F401
from app.tests.test_model_manager import admin  # noqa: F401

BASE = "/api/v1/admin/providers"
OLLAMA = {"slug": "pc-ram", "name": "PC de Ram", "kind": "ollama", "baseUrl": "https://gpu.example.com",
          "secretEnv": "PROVIDER_PC_RAM", "hardware": {"gpu": "RTX 3060", "vram_gb": 12}}


@pytest.fixture
def remote(monkeypatch):
    """Faux serveur distant : un VRAI appel de connecteur n'est possible que sur une vraie machine (pilot_e2e.py)."""
    fake = FakeEngine()
    monkeypatch.setattr(provider_service, "build_engine", lambda p: fake)
    monkeypatch.setattr(provider_service, "_record_error", lambda slug, exc: None)
    return fake


def test_kinds_are_honest_about_colab(admin):
    kinds = {k["key"]: k for k in admin.get(f"{BASE}/kinds").json()}
    assert kinds["colab_manual"]["routable"] is False and "interdit" in kinds["colab_manual"]["notes"]
    assert kinds["zerogpu"]["streaming"] is False


def test_secret_value_never_returned_and_bad_env_refused(admin, monkeypatch):
    monkeypatch.setenv("PROVIDER_PC_RAM", "super-secret-token")
    r = admin.post(BASE, json=OLLAMA)
    assert r.status_code == 201 and "super-secret-token" not in r.text
    assert r.json()["secretConfigured"] is True and r.json()["quotaRemaining"] is None
    assert r.json()["hardware"]["ramGb"] is None  # non communiqué = non documenté
    bad = admin.post(BASE, json={**OLLAMA, "slug": "x-evil", "secretEnv": "DATABASE_URL"})
    assert bad.status_code == 400


def test_cannot_enable_without_successful_test_nor_link_colab(admin, remote):
    admin.post(BASE, json=OLLAMA)
    assert admin.patch(f"{BASE}/pc-ram", json={"enabled": True}).status_code == 400
    c = admin.post(BASE, json={"slug": "colab-1", "name": "Colab", "kind": "colab_manual"})
    assert c.json()["status"] == "manual"
    assert admin.patch(f"{BASE}/colab-1", json={"enabled": True}).status_code == 400


def test_test_connection_records_real_result_and_disables_on_failure(admin, remote):
    admin.post(BASE, json=OLLAMA)
    ok = admin.post(f"{BASE}/pc-ram/test").json()
    assert ok["status"] == "online" and ok["provider"]["resources"]["installedModels"] == ["qwen2.5-coder:7b"]
    assert admin.patch(f"{BASE}/pc-ram", json={"enabled": True}).json()["enabled"] is True
    remote.available = False
    down = admin.post(f"{BASE}/pc-ram/test").json()
    assert down["status"] == "offline" and down["provider"]["enabled"] is False


def test_router_uses_linked_provider_and_never_substitutes(admin, gw, key, db, engine, remote):
    make_model(db)
    admin.post(BASE, json=OLLAMA)
    admin.post(f"{BASE}/pc-ram/test")
    admin.patch(f"{BASE}/pc-ram", json={"enabled": True})
    assert admin.put(f"{BASE}/pc-ram/models", json={"modelSlug": "dark-code-01", "remoteName": "qwen2.5-coder:1.5b"}).status_code == 200
    ok = gw.post("/v1/chat/completions", json=BODY, headers=auth(key))
    assert ok.status_code == 200 and remote.calls and not engine.calls  # a servi le fournisseur, pas le moteur global
    assert remote.calls[-1]["model"] == "qwen2.5-coder:1.5b"
    admin.patch(f"{BASE}/pc-ram", json={"enabled": False})
    none = gw.post("/v1/chat/completions", json=BODY, headers=auth(key))
    assert none.status_code == 503 and none.json()["error"]["code"] == "no_provider_available"
    assert not engine.calls  # aucun basculement silencieux vers le moteur global


def test_model_without_link_keeps_legacy_path(gw, key, db, engine):
    make_model(db)
    assert gw.post("/v1/chat/completions", json=BODY, headers=auth(key)).status_code == 200 and engine.calls


def test_quota_error_suspends_provider(admin, db, remote):
    admin.post(BASE, json=OLLAMA)
    p = db.scalar(select(InferenceProvider))
    provider_service.note_error(db, p, "quota", quota=True)
    db.commit()
    assert p.last_status == "quota_exhausted" and p.suspended_until is not None
    assert admin.get(BASE).json()[0]["status"] == "quota_exhausted"


def test_link_rejects_wrong_category(admin, db, remote):
    make_model(db, slug="dark-img", category="image", engine_key="comfyui", repo=None)
    admin.post(BASE, json=OLLAMA)
    r = admin.put(f"{BASE}/pc-ram/models", json={"modelSlug": "dark-img"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "provider_category_mismatch"


def test_delete_provider(admin, remote):
    admin.post(BASE, json=OLLAMA)
    assert admin.delete(f"{BASE}/pc-ram").status_code == 204
    assert admin.get(BASE).json() == []
