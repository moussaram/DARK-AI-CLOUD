import pytest
from sqlalchemy import select

from app.api.dependencies import get_media_engine_factory
from app.core.money import to_micro
from app.database.models import Generation, MediaJob, Model, PricingRule, UsageRecord, User
from app.engines.base import EngineUnavailableError, MediaState
from app.services import media_service as svc
from app.services import model_registry as registry
from app.tests.fakes import FakeMediaEngine, media_factory_for
from app.tests.test_code_ai import auth, gw, key  # noqa: F401

IMG = {"model": "dark-image-01", "prompt": "un chat", "n": 2}
VID = {"model": "dark-video-01", "prompt": "une mer", "duration_seconds": 5}


@pytest.fixture
def media(app, monkeypatch):
    fake = FakeMediaEngine()
    app.dependency_overrides[get_media_engine_factory] = lambda: media_factory_for(fake)
    monkeypatch.setattr(svc, "POLL_INTERVAL_SECONDS", 0)
    return fake


def make_media_model(db, slug="dark-image-01", category="image", status="available", price="0.5"):
    registry.sync_engines(db)
    m = Model(slug=slug, name=slug, category=category, engine_key="comfyui", status=status, is_public=True,
              source_provider="huggingface", source_repo="org/model", license_name="Apache-2.0",
              license_commercial_use="yes")
    db.add(m)
    db.flush()
    if price is not None:
        col = "per_image_micro" if category == "image" else "per_video_micro"
        db.add(PricingRule(model_id=m.id, **{col: to_micro(price)}))
    db.commit()
    return m


def wallet(client):
    return client.get("/api/v1/wallet").json()


def test_media_routes_require_api_key(gw):
    assert gw.post("/v1/images/generations", json=IMG).status_code == 401
    assert gw.get("/v1/jobs/00000000-0000-0000-0000-000000000000").status_code == 401


def test_unknown_and_unavailable_models_never_start_anything(db, media, key, gw):
    assert gw.post("/v1/images/generations", json=IMG, headers=auth(key)).status_code == 404
    make_media_model(db, status="registered")
    r = gw.post("/v1/images/generations", json=IMG, headers=auth(key))
    assert r.status_code == 503 and r.json()["error"]["code"] == "model_unavailable"
    assert media.submitted == [] and db.query(MediaJob).count() == 0


def test_without_integrated_engine_answers_501_and_bills_nothing(db, key, gw, client):
    make_media_model(db)  # aucun faux moteur injecté : l'usine réelle refuse
    r = gw.post("/v1/images/generations", json=IMG, headers=auth(key))
    assert r.status_code == 501 and r.json()["error"]["code"] == "engine_not_integrated"
    assert wallet(client) == {"balance": 100.0, "pending": 0.0} and db.query(Generation).count() == 0


def test_image_job_completes_bills_flat_price_and_serves_files(db, media, key, gw, client):
    make_media_model(db)
    r = gw.post("/v1/images/generations", json=IMG, headers=auth(key))
    assert r.status_code == 202
    job_id = r.json()["job_id"]
    job = gw.get(f"/v1/jobs/{job_id}", headers=auth(key)).json()
    assert job["status"] == "completed" and job["progress"] == 100
    assert len(job["files"]) == 2  # le moteur en a renvoyé 3, seuls n=2 sont livrés et facturés
    assert gw.get(job["files"][0], headers=auth(key)).content == b"\x89PNG-0"
    assert gw.get(job["files"][0], headers=auth(key)).headers["content-type"] == "image/png"
    assert wallet(client) == {"balance": pytest.approx(99.0), "pending": 0.0}  # 2 × 0,5
    assert db.scalar(select(UsageRecord)).cost_micro == to_micro(1)
    assert gw.get(f"/v1/jobs/{job_id}/files/2", headers=auth(key)).status_code == 404


def test_engine_failure_releases_reservation(db, media, key, gw, client):
    make_media_model(db)
    media.script = [MediaState("failed", 0, error="boom")]
    job_id = gw.post("/v1/images/generations", json=IMG, headers=auth(key)).json()["job_id"]
    job = gw.get(f"/v1/jobs/{job_id}", headers=auth(key)).json()
    assert job["status"] == "failed" and job["error"] == "engine_error" and job["files"] == []
    assert wallet(client) == {"balance": 100.0, "pending": 0.0}
    assert db.scalar(select(Generation)).status == "failed"


def test_engine_unreachable_at_submit_fails_cleanly(db, media, key, gw, client):
    make_media_model(db)
    media.submit_error = EngineUnavailableError("injoignable")
    job_id = gw.post("/v1/images/generations", json=IMG, headers=auth(key)).json()["job_id"]
    assert gw.get(f"/v1/jobs/{job_id}", headers=auth(key)).json()["error"] == "engine_unavailable"
    assert wallet(client)["pending"] == 0.0


def test_insufficient_credits_and_missing_price(db, media, key, gw):
    make_media_model(db, price="60")  # 2 × 60 > 100
    r = gw.post("/v1/images/generations", json=IMG, headers=auth(key))
    assert r.status_code == 402 and media.submitted == []
    make_media_model(db, slug="dark-video-01", category="video", price=None)
    r = gw.post("/v1/videos/generations", json=VID, headers=auth(key))
    assert r.status_code == 503 and r.json()["error"]["code"] == "pricing_not_configured"


def test_video_job_endpoint_and_category_isolation(db, media, key, gw):
    make_media_model(db, slug="dark-video-01", category="video")
    media.script = [MediaState("completed", 100, files=(("mp4", b"vid"),))]
    job_id = gw.post("/v1/videos/generations", json=VID, headers=auth(key)).json()["job_id"]
    assert gw.get(f"/v1/videos/{job_id}", headers=auth(key)).json()["status"] == "completed"
    make_media_model(db)
    img = gw.post("/v1/images/generations", json=IMG, headers=auth(key)).json()["job_id"]
    assert gw.get(f"/v1/videos/{img}", headers=auth(key)).status_code == 404  # une image n'est pas une vidéo
    wrong = gw.post("/v1/images/generations", json={**IMG, "model": "dark-video-01"}, headers=auth(key))
    assert wrong.status_code == 400 and wrong.json()["error"]["code"] == "model_category_mismatch"


def test_cannot_cancel_finished_job_and_unknown_job_is_404(db, media, key, gw):
    make_media_model(db)
    job_id = gw.post("/v1/images/generations", json=IMG, headers=auth(key)).json()["job_id"]
    assert gw.delete(f"/v1/jobs/{job_id}", headers=auth(key)).status_code == 409
    assert gw.get("/v1/jobs/00000000-0000-0000-0000-000000000000", headers=auth(key)).status_code == 404


def test_timeout_cancels_engine_and_fails(db, media, key, gw, client, monkeypatch):
    make_media_model(db)
    media.script = [MediaState("running", 10)]
    monkeypatch.setattr(svc, "JOB_TIMEOUT_SECONDS", -1)
    job_id = gw.post("/v1/images/generations", json=IMG, headers=auth(key)).json()["job_id"]
    assert gw.get(f"/v1/jobs/{job_id}", headers=auth(key)).json()["error"] == "timeout"
    assert media.cancelled == ["eng-job-1"] and wallet(client)["pending"] == 0.0


def test_recover_interrupted_releases_reservations(db, media, key, gw, client):
    make_media_model(db)
    from app.services import billing_service

    user_id = db.scalar(select(User.id))
    gen = billing_service.begin_generation(db, user_id=user_id, api_key_id=None, model_id=None, model_slug="dark-image-01",
                                           category="image", request_id="req_x", is_stream=False,
                                           reserve_micro=to_micro(1), idempotency_key=None)
    db.add(MediaJob(user_id=user_id, generation_id=gen.id, model_slug="dark-image-01", category="image", status="running"))
    db.commit()
    assert wallet(client)["pending"] == 1.0
    assert svc.recover_interrupted(db) == 1
    assert wallet(client)["pending"] == 0.0 and db.scalar(select(MediaJob)).error_code == "interrupted"


def test_dashboard_session_routes_serve_same_jobs_without_api_key(db, media, key, client):
    make_media_model(db)
    r = client.post("/api/v1/playground/images/generations", json=IMG)
    assert r.status_code == 202
    job = client.get(f"/api/v1/playground/jobs/{r.json()['job_id']}").json()
    assert job["status"] == "completed" and job["url"].startswith("/api/v1/playground/jobs/")
    assert client.get(job["files"][1]).content == b"\x89PNG-1"
    assert db.scalar(select(Generation)).api_key_id is None
    assert client.post("/api/v1/playground/images/generations", json=IMG,
                       headers={"Origin": "https://evil.example"}).status_code == 403


def test_dashboard_media_requires_login(db, media, gw):
    assert gw.get("/api/v1/playground/jobs/00000000-0000-0000-0000-000000000000").status_code == 401
