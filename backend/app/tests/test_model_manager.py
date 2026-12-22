import asyncio
import hashlib
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.dependencies import get_engine_factory
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.database.models import DownloadJob, Model, ModelFile, User
from app.engines.base import EngineError, EngineUnavailableError
from app.services import hardware, model_manager as mgr
from app.services.hf_client import HuggingFaceClient, SourceError, get_hf_client
from app.tests.conftest import ORIGIN, register
from app.tests.fakes import FakeEngine, factory_for

OLLAMA_MODEL = {
    "slug": "dark-code-01", "name": "Dark Code 01", "category": "code", "engine": "ollama",
    "sourceProvider": "ollama", "sourceRepo": "qwen2.5-coder:1.5b", "licenseName": "Apache-2.0",
    "licenseCommercialUse": "yes",
    "version": {"version": "1.0", "quantization": "Q4_K_M", "diskSizeGb": 1, "minRamGb": 4},
}
HF_MODEL = {**OLLAMA_MODEL, "slug": "dark-hf-01", "sourceProvider": "huggingface", "sourceRepo": "org/model-gguf",
            "version": {"version": "1.0", "revision": "abc123def", "quantization": "Q4_K_M", "minRamGb": 4}}

GGUF_Q4 = b"GGUF-Q4-" * 1000
GGUF_Q8 = b"GGUF-Q8-" * 2000


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def hf_handler(q4_bytes=GGUF_Q4, tamper=False):
    tree = [
        {"type": "file", "path": "model-Q4_K_M.gguf", "size": len(GGUF_Q4), "lfs": {"oid": sha(GGUF_Q4), "size": len(GGUF_Q4)}},
        {"type": "file", "path": "model-Q8_0.gguf", "size": len(GGUF_Q8), "lfs": {"oid": sha(GGUF_Q8), "size": len(GGUF_Q8)}},
        {"type": "file", "path": "pytorch_model.bin", "size": 5},
        {"type": "file", "path": "README.md", "size": 3},
        {"type": "directory", "path": "sub"},
    ]

    def handler(request: httpx.Request):
        if request.url.path == "/api/models/org/model-gguf/tree/abc123def":
            return httpx.Response(200, json=tree)
        if request.url.path == "/org/model-gguf/resolve/abc123def/model-Q4_K_M.gguf":
            return httpx.Response(200, content=(b"X" * len(GGUF_Q4)) if tamper else q4_bytes)
        return httpx.Response(404)

    return handler


@pytest.fixture(autouse=True)
def fake_hardware(monkeypatch):
    monkeypatch.setattr(hardware, "free_disk_gb", lambda path: 500.0)
    monkeypatch.setattr(hardware, "total_ram_gb", lambda: 16.0)
    monkeypatch.setattr(hardware, "has_nvidia_gpu", lambda: False)
    monkeypatch.setattr(hardware, "available_ram_gb", lambda: 16.0)
    monkeypatch.setattr(hardware.os, "cpu_count", lambda: 8)


@pytest.fixture
def engine(app):
    fake = FakeEngine()
    fake.installed = []
    app.dependency_overrides[get_engine_factory] = lambda: factory_for(fake)
    return fake


@pytest.fixture
def use_hf(app):
    def _use(handler):
        app.dependency_overrides[get_hf_client] = lambda: HuggingFaceClient(
            "https://huggingface.co", None, transport=httpx.MockTransport(handler))
    return _use


@pytest.fixture
def admin(client, db):
    register(client, email="admin@example.com")
    db.scalar(select(User)).role = "admin"
    db.commit()
    return client


def create(admin, payload=OLLAMA_MODEL):
    assert admin.post("/api/v1/admin/models", json=payload).status_code == 201


def act(admin, slug, action):
    return admin.post(f"/api/v1/admin/model-manager/{slug}/{action}")


# ---------- accès ----------

def test_actions_are_whitelisted_and_admin_only(admin, client, app):
    create(admin)
    assert act(admin, "dark-code-01", "rm -rf").status_code == 422
    assert act(admin, "dark-code-01", "bash").status_code == 422
    plain = TestClient(app, headers=ORIGIN)
    register(plain, email="u@example.com")
    assert plain.get("/api/v1/admin/model-manager").status_code == 403
    assert act(plain, "dark-code-01", "download").status_code == 403
    assert act(admin, "inconnu", "verify").status_code == 404


def test_list_uses_frontend_shape(admin):
    create(admin)
    row = admin.get("/api/v1/admin/model-manager").json()[0]
    assert row == {"id": "dark-code-01", "name": "Dark Code 01", "hfRepo": "qwen2.5-coder:1.5b",
                   "modelId": "dark-code-01", "license": "Apache-2.0", "category": "code", "weightsFormat": "—",
                   "engine": "ollama", "download": {"status": "none", "progress": 0}, "deploy": "not_deployed"}


# ---------- contrôles préalables ----------

def test_verify_reports_checks_and_restores_state(admin, engine):
    create(admin, {**OLLAMA_MODEL, "licenseCommercialUse": "unknown"})
    body = act(admin, "dark-code-01", "verify").json()
    checks = {c["name"]: c["status"] for c in body["checks"]}
    assert checks["Licence"] == "fail" and checks["Moteur"] == "ok" and checks["Mémoire"] == "ok"
    assert body["model"]["deploy"] == "not_deployed"
    assert admin.get("/api/v1/admin/models/dark-code-01").json()["status"] == "registered"


def test_download_refused_without_commercial_license(admin, engine, db):
    create(admin, {**OLLAMA_MODEL, "licenseCommercialUse": "no"})
    r = act(admin, "dark-code-01", "download")
    assert r.status_code == 409 and r.json()["error"]["code"] == "preflight_failed"
    assert "Licence" in r.json()["error"]["message"]
    assert engine.pulled == [] and db.query(DownloadJob).count() == 0
    assert admin.get("/api/v1/admin/models/dark-code-01").json()["status"] == "registered"


def test_download_refused_when_ram_insufficient(admin, engine):
    create(admin, {**OLLAMA_MODEL, "version": {"version": "1.0", "minRamGb": 64, "diskSizeGb": 1}})
    r = act(admin, "dark-code-01", "download")
    assert r.status_code == 409 and "Mémoire" in r.json()["error"]["message"]
    assert engine.pulled == []


def test_download_refused_when_disk_insufficient(admin, engine, monkeypatch):
    monkeypatch.setattr(get_settings(), "ollama_models_dir", Path("/tmp"))
    monkeypatch.setattr(hardware, "free_disk_gb", lambda path: 0.5)
    create(admin)
    r = act(admin, "dark-code-01", "download")
    assert r.status_code == 409 and "Espace disque" in r.json()["error"]["message"]


def test_engine_not_integrated_blocks_download(admin, engine):
    create(admin, {**OLLAMA_MODEL, "slug": "dark-vllm", "engine": "vllm", "sourceProvider": "huggingface",
                   "sourceRepo": "org/model", "version": {"version": "1", "revision": "abc123def", "minRamGb": 2}})
    r = act(admin, "dark-vllm", "download")
    assert r.status_code == 409 and "Moteur" in r.json()["error"]["message"]


def test_engine_api_names_nothing_executable():
    # Le gestionnaire n'importe ni subprocess ni os.system : aucune exécution de commande possible.
    source = Path(mgr.__file__).read_text()
    for forbidden in ("subprocess", "os.system", "shell=True", "eval(", "exec("):
        assert forbidden not in source


# ---------- cycle Ollama complet ----------

def test_full_ollama_lifecycle(admin, engine, db, app):
    create(admin)
    r = act(admin, "dark-code-01", "download")
    assert r.status_code == 202
    assert r.json()["model"]["download"] == {"status": "completed", "progress": 100}
    assert engine.pulled == ["qwen2.5-coder:1.5b"]
    assert admin.get("/api/v1/admin/models/dark-code-01").json()["status"] == "installed"

    r = act(admin, "dark-code-01", "deploy")
    assert r.status_code == 200 and r.json()["model"]["deploy"] == "deployed"
    assert admin.get("/api/v1/admin/models/dark-code-01").json()["status"] == "available"

    # un modèle disponible ne peut pas être supprimé
    r = act(admin, "dark-code-01", "delete")
    assert r.status_code == 409 and r.json()["error"]["code"] == "invalid_state"

    r = act(admin, "dark-code-01", "stop")
    assert r.json()["model"]["deploy"] == "stopped" and engine.unloaded == ["qwen2.5-coder:1.5b"]
    assert admin.get("/api/v1/admin/models/dark-code-01").json()["status"] == "stopped"

    r = act(admin, "dark-code-01", "delete")
    assert r.status_code == 200 and r.json()["model"] is None
    assert engine.deleted == ["qwen2.5-coder:1.5b"]
    assert admin.get("/api/v1/admin/models/dark-code-01").status_code == 404


def test_deploy_fails_honestly_when_model_not_really_served(admin, engine, db):
    create(admin)
    act(admin, "dark-code-01", "download")
    engine.installed.clear()  # le moteur a perdu le modèle
    r = act(admin, "dark-code-01", "deploy")
    assert r.status_code == 200 and r.json()["model"]["deploy"] == "error"
    assert admin.get("/api/v1/admin/models/dark-code-01").json()["status"] == "failed"


def test_pull_failure_marks_job_and_model_failed(admin, engine, db):
    create(admin)
    engine.pull_error = EngineError("Ollama n'a pas pu télécharger ce modèle.")
    r = act(admin, "dark-code-01", "download")
    assert r.json()["model"]["download"]["status"] == "failed"
    job = db.scalar(select(DownloadJob))
    assert job.status == "failed" and "Ollama" in job.error
    assert admin.get("/api/v1/admin/models/dark-code-01").json()["status"] == "failed"
    # on peut réessayer depuis « failed »
    engine.pull_error = None
    assert act(admin, "dark-code-01", "download").json()["model"]["download"]["status"] == "completed"


def test_delete_with_engine_down_deletes_nothing(admin, engine):
    create(admin)
    act(admin, "dark-code-01", "download")
    engine.error = EngineUnavailableError("injoignable")
    assert act(admin, "dark-code-01", "delete").status_code == 503
    engine.error = None
    assert admin.get("/api/v1/admin/models/dark-code-01").status_code == 200


def test_delete_keeps_engine_model_shared_with_another_entry(admin, engine, db):
    create(admin)
    create(admin, {**OLLAMA_MODEL, "slug": "dark-code-02"})
    act(admin, "dark-code-01", "download")
    act(admin, "dark-code-02", "download")
    act(admin, "dark-code-01", "delete")
    assert engine.deleted == []  # le tag est encore utilisé par dark-code-02


def test_cancel_orphan_job(admin, engine, db):
    create(admin)
    model = db.scalar(select(Model))
    model.status = "downloading"
    db.add(DownloadJob(model_id=model.id, kind="ollama_pull", status="running"))
    db.commit()
    assert act(admin, "dark-code-01", "download").status_code == 409  # déjà en cours / mauvais état
    r = act(admin, "dark-code-01", "cancel")
    assert r.status_code == 200 and r.json()["model"]["download"]["status"] == "cancelled"
    assert admin.get("/api/v1/admin/models/dark-code-01").json()["status"] == "registered"
    assert act(admin, "dark-code-01", "cancel").status_code == 409


def test_recover_interrupted_marks_failed(db, admin, engine):
    create(admin)
    model = db.scalar(select(Model))
    model.status = "downloading"
    db.add(DownloadJob(model_id=model.id, kind="ollama_pull", status="running"))
    db.commit()
    assert mgr.recover_interrupted(db) == 1
    db.expire_all()
    assert db.scalar(select(Model)).status == "failed" and db.scalar(select(DownloadJob)).status == "failed"


# ---------- Hugging Face ----------

def test_hf_discovery_selects_one_safe_file_and_never_pickle(admin, engine, use_hf, db):
    use_hf(hf_handler())
    create(admin, HF_MODEL)
    body = act(admin, "dark-hf-01", "verify").json()
    assert {c["name"]: c["status"] for c in body["checks"]}["Fichiers"] == "ok"
    files = admin.get("/api/v1/admin/models/dark-hf-01").json()["versions"][0]["files"]
    assert [f["path"] for f in files] == ["model-Q4_K_M.gguf"]  # ni Q8, ni .bin, ni README
    assert files[0]["sha256"] == sha(GGUF_Q4)


def test_hf_download_verifies_sha_and_stores_file(admin, engine, use_hf, db):
    use_hf(hf_handler())
    create(admin, HF_MODEL)
    r = act(admin, "dark-hf-01", "download")
    assert r.json()["model"]["download"] == {"status": "completed", "progress": 100}
    stored = get_settings().storage_dir / "models" / "dark-hf-01" / "1.0" / "model-Q4_K_M.gguf"
    assert stored.read_bytes() == GGUF_Q4 and not list(stored.parent.glob("*.part"))
    f = db.scalar(select(ModelFile))
    assert f.verified_at is not None and f.sha256 == sha(GGUF_Q4)
    assert admin.get("/api/v1/admin/models/dark-hf-01").json()["status"] == "installed"
    # vérification d'intégrité locale d'un modèle installé
    checks = act(admin, "dark-hf-01", "verify").json()["checks"]
    assert any(c["name"].startswith("Fichier") and c["status"] == "ok" for c in checks)
    # le déploiement d'un modèle HF n'est pas intégré : refus honnête
    r = act(admin, "dark-hf-01", "deploy")
    assert r.status_code == 501 and r.json()["error"]["code"] == "deploy_not_supported"
    assert admin.get("/api/v1/admin/models/dark-hf-01").json()["status"] == "installed"
    # suppression : fichiers effacés
    assert act(admin, "dark-hf-01", "delete").status_code == 200
    assert not stored.parent.exists()


def test_hf_corrupted_file_is_rejected_and_removed(admin, engine, use_hf, db):
    use_hf(hf_handler(tamper=True))
    create(admin, HF_MODEL)
    r = act(admin, "dark-hf-01", "download")
    assert r.json()["model"]["download"]["status"] == "failed"
    job = db.scalar(select(DownloadJob))
    assert "sha256" in job.error
    base = get_settings().storage_dir / "models" / "dark-hf-01" / "1.0"
    assert not (base / "model-Q4_K_M.gguf").exists() and not list(base.glob("*.part"))
    assert admin.get("/api/v1/admin/models/dark-hf-01").json()["status"] == "failed"


def test_hf_requires_pinned_revision(admin, engine, use_hf):
    use_hf(hf_handler())
    payload = {**HF_MODEL, "slug": "dark-hf-main", "version": {"version": "1.0", "revision": "main", "minRamGb": 4}}
    create(admin, payload)
    r = act(admin, "dark-hf-main", "download")
    assert r.status_code == 409 and "Révision" in r.json()["error"]["message"]


def test_hf_ambiguous_gguf_is_not_guessed(admin, engine, use_hf):
    use_hf(hf_handler())
    payload = {**HF_MODEL, "slug": "dark-hf-amb", "version": {"version": "1.0", "revision": "abc123def", "minRamGb": 4}}
    create(admin, payload)
    r = act(admin, "dark-hf-amb", "verify")
    assert r.status_code == 409 and r.json()["error"]["code"] == "file_selection_ambiguous"
    assert admin.get("/api/v1/admin/models/dark-hf-amb").json()["status"] == "registered"


def test_hf_client_rejects_hostile_inputs(tmp_path):
    client = HuggingFaceClient("https://huggingface.co", None, transport=httpx.MockTransport(lambda r: httpx.Response(200)))
    with pytest.raises(SourceError):
        asyncio.run(client.list_files("../../etc", "main"))
    with pytest.raises(SourceError):
        asyncio.run(client.list_files("org/model", "../x"))
    for bad in ("../x.gguf", "/etc/passwd", "w.pt", "w.bin"):
        with pytest.raises(SourceError):
            asyncio.run(client.download("org/model", "abc", bad, tmp_path / "x", lambda n: None, None, None))


def test_storage_paths_cannot_escape():
    for bad in ("../x", "..", "a/../../b", ""):
        with pytest.raises(AppError):
            mgr.model_dir(bad)
