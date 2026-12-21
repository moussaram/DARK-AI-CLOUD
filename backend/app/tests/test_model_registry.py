import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database.models import AuditLog, Model
from app.database.models.model_registry import ModelStatus
from app.services import model_registry as svc
from app.tests.conftest import ORIGIN, register

PAYLOAD = {
    "slug": "dark-code-01",
    "name": "Dark Code 01",
    "description": "Assistant de code",
    "category": "code",
    "engine": "ollama",
    "sourceProvider": "ollama",
    "sourceRepo": "qwen2.5-coder:7b",
    "licenseName": "Apache-2.0",
    "licenseCommercialUse": "yes",
    "capabilities": ["Génération de code"],
    "version": {"version": "1.0", "quantization": "Q4_K_M", "parametersBillion": 7, "contextLength": 32768,
                "minRamGb": 8, "diskSizeGb": 4.7, "requiresGpu": False},
}


@pytest.fixture
def admin(client, db):
    register(client, email="admin@example.com")
    from app.database.models import User
    u = db.scalar(select(User))
    u.role = "admin"
    db.commit()
    return client


def test_admin_routes_require_admin(client, app):
    assert client.get("/api/v1/admin/models").status_code == 401
    register(client)
    assert client.get("/api/v1/admin/models").status_code == 403
    assert client.post("/api/v1/admin/models", json=PAYLOAD).status_code == 403


def test_create_model_starts_registered_and_never_available(admin):
    r = admin.post("/api/v1/admin/models", json=PAYLOAD)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["id"] == "dark-code-01" and body["status"] == "registered" and body["isPublic"] is False
    assert body["versions"][0]["version"] == "1.0" and body["versions"][0]["files"] == []
    # le statut ne peut pas être imposé par l'administrateur
    r = admin.post("/api/v1/admin/models", json={**PAYLOAD, "slug": "dark-code-02", "status": "available"})
    assert r.json()["status"] == "registered"
    r = admin.patch("/api/v1/admin/models/dark-code-01", json={"status": "available"})
    assert r.json()["status"] == "registered"


@pytest.mark.parametrize("override", [
    {"slug": "Mauvais Slug"},
    {"engine": "bash"},
    {"engine": "comfyui"},  # ne prend pas en charge « code »
    {"sourceRepo": "pas valide !"},
    {"sourceProvider": "huggingface", "sourceRepo": "sans-organisation"},
    {"sourceProvider": "local", "sourceRepo": "x/y"},
    {"licenseUrl": "javascript:alert(1)"},
    {"category": "audio"},
])
def test_create_validation(admin, override):
    assert admin.post("/api/v1/admin/models", json={**PAYLOAD, **override}).status_code == 422


def test_duplicate_slug(admin):
    admin.post("/api/v1/admin/models", json=PAYLOAD)
    r = admin.post("/api/v1/admin/models", json=PAYLOAD)
    assert r.status_code == 409 and r.json()["error"]["code"] == "model_slug_taken"


def test_publication_requires_commercial_license(admin):
    admin.post("/api/v1/admin/models", json={**PAYLOAD, "licenseCommercialUse": "unknown"})
    r = admin.patch("/api/v1/admin/models/dark-code-01", json={"isPublic": True})
    assert r.status_code == 400 and r.json()["error"]["code"] == "license_not_commercial"
    admin.patch("/api/v1/admin/models/dark-code-01", json={"licenseCommercialUse": "yes"})
    assert admin.patch("/api/v1/admin/models/dark-code-01", json={"isPublic": True}).json()["isPublic"] is True


def test_public_catalog_only_lists_published_and_never_fakes_availability(admin, app):
    admin.post("/api/v1/admin/models", json=PAYLOAD)
    admin.post("/api/v1/admin/models", json={**PAYLOAD, "slug": "dark-code-hidden"})
    admin.patch("/api/v1/admin/models/dark-code-01", json={"isPublic": True})

    visitor = TestClient(app)
    listed = visitor.get("/api/v1/models").json()
    assert [m["id"] for m in listed] == ["dark-code-01"]
    assert listed[0]["status"] == "planned"  # enregistré mais non déployé
    assert {"id", "name", "category", "description", "capabilities", "status", "features", "useCases", "tech"} <= set(listed[0])
    assert {"label": "Contexte", "value": "32 768 tokens"} in listed[0]["tech"]
    assert visitor.get("/api/v1/models/dark-code-01").status_code == 200
    assert visitor.get("/api/v1/models/dark-code-hidden").status_code == 404


def test_public_status_mapping(admin, app, db):
    admin.post("/api/v1/admin/models", json=PAYLOAD)
    model = db.scalar(select(Model))
    for status, expected in [("downloading", "not_connected"), ("failed", "not_connected"),
                             ("stopped", "maintenance"), ("available", "available")]:
        model.status = status
        assert svc.to_public(model).status == expected


def test_state_machine(db, admin):
    admin.post("/api/v1/admin/models", json=PAYLOAD)
    model = db.scalar(select(Model))
    with pytest.raises(svc.InvalidTransitionError):
        svc.transition(db, model, ModelStatus.AVAILABLE)  # impossible directement depuis « registered »
    svc.transition(db, model, ModelStatus.DOWNLOADING)
    svc.transition(db, model, ModelStatus.INSTALLED)
    svc.transition(db, model, ModelStatus.DEPLOYING)
    svc.transition(db, model, ModelStatus.AVAILABLE)
    with pytest.raises(svc.InvalidTransitionError):
        svc.transition(db, model, ModelStatus.REGISTERED)


def test_delete_rules(admin, db):
    admin.post("/api/v1/admin/models", json=PAYLOAD)
    model = db.scalar(select(Model))
    model.status = "available"
    db.commit()
    r = admin.delete("/api/v1/admin/models/dark-code-01")
    assert r.status_code == 409 and r.json()["error"]["code"] == "model_not_deletable"
    db.refresh(model)
    model.status = "registered"
    db.commit()
    assert admin.delete("/api/v1/admin/models/dark-code-01").status_code == 204
    assert admin.get("/api/v1/admin/models/dark-code-01").status_code == 404


def test_source_locked_once_installed(admin, db):
    admin.post("/api/v1/admin/models", json=PAYLOAD)
    model = db.scalar(select(Model))
    model.status = "installed"
    db.commit()
    r = admin.patch("/api/v1/admin/models/dark-code-01", json={"sourceRepo": "autre:1b"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "source_locked"


def test_versions_and_files(admin):
    admin.post("/api/v1/admin/models", json=PAYLOAD)
    r = admin.post("/api/v1/admin/models/dark-code-01/versions", json={"version": "1.1", "quantization": "Q8_0"})
    assert r.status_code == 201 and len(r.json()["versions"]) == 2
    assert admin.post("/api/v1/admin/models/dark-code-01/versions", json={"version": "1.1"}).status_code == 409

    good = {"path": "model.safetensors", "sizeBytes": 123, "sha256": "a" * 64, "fileFormat": "safetensors"}
    r = admin.post("/api/v1/admin/models/dark-code-01/versions/1.1/files", json=good)
    assert r.status_code == 201
    assert r.json()["versions"][1]["files"][0]["path"] == "model.safetensors"
    assert admin.post("/api/v1/admin/models/dark-code-01/versions/1.1/files", json=good).status_code == 409
    assert admin.post("/api/v1/admin/models/dark-code-01/versions/9.9/files", json=good).status_code == 404


@pytest.mark.parametrize("bad", [
    {"path": "../../etc/passwd"},
    {"path": "/etc/passwd"},
    {"path": "a/../b.gguf"},
    {"path": "weights.pt"},
    {"path": "weights.bin"},
    {"path": "model.ckpt"},
    {"path": "ok.gguf", "sha256": "xyz"},
    {"path": "ok.gguf", "fileFormat": "exe"},
    {"path": "bad name.gguf"},
])
def test_file_validation_blocks_traversal_and_pickle(admin, bad):
    admin.post("/api/v1/admin/models", json=PAYLOAD)
    assert admin.post("/api/v1/admin/models/dark-code-01/versions/1.0/files", json=bad).status_code == 422


def test_engines_whitelist_and_audit(admin, db):
    engines = admin.get("/api/v1/admin/engines").json()
    assert {e["key"] for e in engines} == {"ollama", "vllm", "comfyui", "diffusers"}
    admin.post("/api/v1/admin/models", json=PAYLOAD)
    assert "model.create" in {a.action for a in db.scalars(select(AuditLog))}
