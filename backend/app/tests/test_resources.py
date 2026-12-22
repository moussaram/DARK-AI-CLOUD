import os
import time
from datetime import timedelta

from app.core.config import get_settings
from app.core.time import utcnow
from app.database.models import MediaJob, User
from app.services import hardware, model_manager as mgr, resource_planner as planner
from app.services import media_service
from app.services.hardware import Gpu, Profile
from app.tests.test_model_manager import OLLAMA_MODEL, act, admin, create, engine, fake_hardware  # noqa: F401


def prof(ram=16.0, avail=None, cores=8, gpus=()):
    return Profile(ram, ram if avail is None else avail, cores, tuple(gpus), False)


# ---------- évaluation ----------

def test_small_model_without_gpu_runs_on_cpu():
    fit = planner.assess(planner.Needs(1.0, 4), prof())
    assert fit.verdict == "ok" and fit.mode == "cpu" and any("Aucun GPU" in r for r in fit.reasons)


def test_gpu_used_only_when_vram_is_sufficient():
    big = prof(gpus=[Gpu("RTX", 24, 20)])
    assert planner.assess(planner.Needs(4.7, 8), big).mode == "gpu"
    small = prof(gpus=[Gpu("GTX", 4, 3.5)])
    fit = planner.assess(planner.Needs(4.7, 8), small)
    assert fit.mode == "cpu" and any("VRAM limitée" in r for r in fit.reasons)


def test_gpu_required_but_vram_too_small_is_too_heavy_with_suggestions():
    fit = planner.assess(planner.Needs(9.0, 12, requires_gpu=True), prof(gpus=[Gpu("GTX", 4, 4)]))
    assert fit.verdict == "too_heavy" and fit.mode is None
    assert any("VRAM insuffisante" in r for r in fit.reasons)
    assert any("infrastructure GPU externe" in s for s in fit.suggestions)
    assert planner.assess(planner.Needs(9.0, 12, requires_gpu=True), prof()).verdict == "too_heavy"


def test_ram_limits_and_available_ram():
    assert planner.assess(planner.Needs(4.7, 8), prof(ram=4)).verdict == "too_heavy"
    tight = planner.assess(planner.Needs(4.7, 8), prof(ram=16, avail=5))
    assert tight.verdict == "tight" and any("RAM disponible limitée" in r for r in tight.reasons)


def test_weak_cpu_and_missing_disk():
    assert planner.assess(planner.Needs(7.0, 10), prof(cores=2)).verdict == "tight"
    fit = planner.assess(planner.Needs(20.0, 30), prof(ram=64), free_disk_gb=10)
    assert fit.verdict == "too_heavy" and any("Disque insuffisant" in r for r in fit.reasons)


def test_ram_estimated_from_size_when_unknown():
    assert planner.ram_needed(planner.Needs(4.0, None)) == 6.0


# ---------- recommandations ----------

def test_recommendation_picks_largest_model_that_fits_commercially():
    options, best = planner.recommend(prof(ram=8), 100)
    assert best.slug == "qwen2-5-coder-7b"
    verdicts = {e.slug: f.verdict for e, f in options}
    assert verdicts["qwen2-5-coder-14b"] == "too_heavy"
    _, tiny = planner.recommend(prof(ram=2), 100)
    assert tiny.slug == "qwen2-5-coder-0-5b"
    _, none = planner.recommend(prof(ram=1), 100)
    assert none is None


def test_recommendation_skips_non_commercial_model():
    options, best = planner.recommend(prof(ram=4.2), 100)  # 3B tient, mais licence non commerciale
    assert best.slug == "qwen2-5-coder-1-5b"


# ---------- API ----------

def test_resource_routes_are_admin_only(client, admin):
    from fastapi.testclient import TestClient
    from app.tests.conftest import ORIGIN, register

    plain = TestClient(client.app, headers=ORIGIN)
    register(plain, email="u@example.com")
    for path in ("/api/v1/admin/hardware", "/api/v1/admin/model-recommendations", "/api/v1/admin/storage"):
        assert plain.get(path).status_code == 403
    assert plain.post("/api/v1/admin/storage/cleanup").status_code == 403


def test_hardware_and_recommendations_endpoints(admin):
    hw = admin.get("/api/v1/admin/hardware").json()
    assert hw["ramTotalGb"] == 16.0 and hw["gpus"] == [] and hw["declared"] is False
    assert any("GPU" in n for n in hw["notes"])
    rec = admin.get("/api/v1/admin/model-recommendations").json()
    assert rec["hardware"]["ramTotalGb"] == 16.0 and "Recommandé" in rec["message"]
    assert [o["slug"] for o in rec["options"] if o["recommended"]] == ["qwen2-5-coder-14b"]
    assert "à re-vérifier" in rec["licenseNotice"]


def test_declared_engine_host_overrides_detection(admin, monkeypatch):
    monkeypatch.setattr(get_settings(), "engine_host_ram_gb", 4.0)
    monkeypatch.setattr(get_settings(), "engine_host_vram_gb", 0.0)
    hw = admin.get("/api/v1/admin/hardware").json()
    assert hw["declared"] is True and hw["ramTotalGb"] == 4.0
    best = [o["slug"] for o in admin.get("/api/v1/admin/model-recommendations").json()["options"] if o["recommended"]]
    assert best == ["qwen2-5-coder-1-5b"]


def test_verify_reports_cpu_mode_and_gpu_requirement(admin, engine):
    create(admin, {**OLLAMA_MODEL, "version": {"version": "1.0", "minRamGb": 4, "diskSizeGb": 1, "requiresGpu": True}})
    checks = {c["name"]: c for c in act(admin, "dark-code-01", "verify").json()["checks"]}
    assert checks["GPU"]["status"] == "warning"


def test_download_refused_when_vram_measured_but_insufficient(admin, engine, monkeypatch):
    monkeypatch.setattr(hardware, "has_nvidia_gpu", lambda: True)
    monkeypatch.setattr(hardware, "nvidia_gpus", lambda: (Gpu("GTX", 4, 3),))
    create(admin, {**OLLAMA_MODEL, "version": {"version": "1.0", "minRamGb": 8, "diskSizeGb": 9, "requiresGpu": True}})
    r = act(admin, "dark-code-01", "download")
    assert r.status_code == 409 and "GPU" in r.json()["error"]["message"] and engine.pulled == []


def test_cleanup_removes_old_temp_files_expired_media_and_optionally_orphans(admin, db):
    root = mgr.models_root()
    old, fresh = root / "m1" / "1.0" / "a.gguf.part", root / "m1" / "1.0" / "b.gguf.part"
    for f in (old, fresh):
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"x" * 100)
    past = time.time() - 3 * 3600
    os.utime(old, (past, past))
    orphan = root / "ghost"
    orphan.mkdir(parents=True, exist_ok=True)
    (orphan / "w.gguf").write_bytes(b"y" * 50)

    from app.services import billing_service

    user_id = db.query(User).first().id
    gen = billing_service.begin_generation(db, user_id=user_id, api_key_id=None, model_id=None, model_slug="x",
                                           category="image", request_id="req_1", is_stream=False, reserve_micro=0,
                                           idempotency_key=None)
    job = MediaJob(user_id=user_id, generation_id=gen.id, model_slug="x", category="image", status="completed",
                   files=["0.png"], finished_at=utcnow() - timedelta(days=30))
    db.add(job)
    db.commit()
    folder = media_service.media_root() / str(job.id)
    folder.mkdir(parents=True)
    (folder / "0.png").write_bytes(b"z" * 10)

    rep = admin.get("/api/v1/admin/storage").json()
    assert rep["tempFiles"] == 1 and rep["expiredMediaJobs"] == 1
    assert {"m1": None, "ghost": None}.items() <= {m["slug"]: m["status"] for m in rep["models"]}.items()

    out = admin.post("/api/v1/admin/storage/cleanup").json()
    assert out["tempFilesRemoved"] == 1 and out["mediaJobsPurged"] == 1 and out["orphansRemoved"] == 0
    assert not old.exists() and fresh.exists() and not folder.exists() and orphan.exists()
    db.refresh(job)
    assert job.files == []

    out = admin.post("/api/v1/admin/storage/cleanup", json={"removeOrphans": True}).json()
    assert out["orphansRemoved"] >= 2 and not orphan.exists() and not old.parent.parent.exists()  # m1 : sans modèle
