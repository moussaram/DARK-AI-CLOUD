from app.tests.test_code_ai import auth, engine, gw, key, make_model  # noqa: F401

IMG = {"model": "dark-image-01", "prompt": "un chat"}
VID = {"model": "dark-video-01", "prompt": "une mer"}


def test_media_routes_require_api_key(gw):
    assert gw.post("/v1/images/generations", json=IMG).status_code == 401
    assert gw.get("/v1/videos/abc").status_code == 401


def test_unknown_image_model_is_404(db, engine, key, gw):
    r = gw.post("/v1/images/generations", json=IMG, headers=auth(key))
    assert r.status_code == 404 and r.json()["error"]["code"] == "model_not_found"


def test_registered_image_model_is_never_served(db, engine, key, gw):
    make_model(db, slug="dark-image-01", status="registered", category="image", engine_key="comfyui", repo=None)
    r = gw.post("/v1/images/generations", json=IMG, headers=auth(key))
    assert r.status_code == 503 and r.json()["error"]["code"] == "model_unavailable"
    assert engine.calls == []


def test_video_generation_and_jobs_are_not_simulated(db, engine, key, gw):
    make_model(db, slug="dark-video-01", status="registered", category="video", engine_key="comfyui", repo=None)
    assert gw.post("/v1/videos/generations", json=VID, headers=auth(key)).status_code == 503
    r = gw.get("/v1/videos/job_1", headers=auth(key))
    assert r.status_code == 404 and r.json()["error"]["code"] == "job_not_found"
