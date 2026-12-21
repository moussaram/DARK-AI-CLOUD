import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.money import to_micro
from app.database.models import ApiKey, Generation, Model, PricingRule, UsageRecord, User, Wallet
from app.engines.base import EngineError, EngineUnavailableError, Usage
from app.tests.conftest import ORIGIN, register
from app.tests.fakes import FakeEngine
from app.tests.test_code_ai import BODY, auth, engine, gw, key, make_model, sse_events  # noqa: F401


def wallet_state(client):
    return client.get("/api/v1/wallet").json()


def test_successful_call_is_billed_exactly(db, engine, key, gw, client):
    make_model(db)
    assert gw.post("/v1/chat/completions", json=BODY, headers=auth(key)).status_code == 200
    # 12 tokens × 0,1/1k + 5 tokens × 0,3/1k = 0,0012 + 0,0015 = 0,0027 crédit
    w = wallet_state(client)
    assert w["balance"] == pytest.approx(100 - 0.0027) and w["pending"] == 0
    tx = client.get("/api/v1/transactions").json()
    assert [t["type"] for t in tx] == ["debit", "credit"]
    assert tx[0]["amount"] == pytest.approx(0.0027) and tx[0]["status"] == "completed"
    usage = client.get("/api/v1/usage").json()
    assert usage["summary"]["totalRequests"] == 1 and usage["summary"]["totalTokens"] == 17
    assert usage["summary"]["totalCost"] == pytest.approx(0.0027)
    assert usage["byModel"] == [{"model": "dark-code-01", "category": "code", "requests": 1}]
    assert len(usage["series"]) == 30 and usage["series"][-1]["requests"] == 1
    recent = client.get("/api/v1/usage/recent").json()
    assert recent[0]["status"] == "success" and recent[0]["tokens"] == 17


def test_max_tokens_always_bounded_for_the_engine(db, engine, key, gw):
    make_model(db)
    gw.post("/v1/chat/completions", json=BODY, headers=auth(key))
    assert engine.calls[0]["params"].max_tokens == 1024  # DEFAULT_MAX_TOKENS
    gw.post("/v1/chat/completions", json={**BODY, "max_tokens": 10}, headers=auth(key))
    assert engine.calls[1]["params"].max_tokens == 10


def test_engine_failure_releases_reservation_and_charges_nothing(db, engine, key, gw, client):
    make_model(db)
    engine.error = EngineUnavailableError("injoignable")
    assert gw.post("/v1/chat/completions", json=BODY, headers=auth(key)).status_code == 503
    assert wallet_state(client) == {"balance": 100.0, "pending": 0.0}
    g = db.scalar(select(Generation))
    assert (g.status, g.cost_micro, g.error_code) == ("failed", 0, "engine_unavailable")
    assert client.get("/api/v1/usage/recent").json()[0]["status"] == "error"
    assert [t["type"] for t in client.get("/api/v1/transactions").json()] == ["credit"]


def test_insufficient_credits_never_calls_the_engine(db, engine, client, gw):
    make_model(db)
    register(client)
    secret = client.post("/api/v1/keys", json={"name": "k"}).json()["secret"]  # portefeuille à 0
    r = gw.post("/v1/chat/completions", json=BODY, headers=auth(secret))
    assert r.status_code == 402 and r.json()["error"]["code"] == "insufficient_credits"
    assert engine.calls == [] and db.query(Generation).count() == 0


def test_reservation_uses_the_maximum_possible_output(db, engine, client, gw):
    from app.services import billing_service
    make_model(db)
    register(client)
    billing_service.credit(db, db.scalar(select(User)).id, to_micro("0.0005"), idempotency_key="s", description="s")
    db.commit()
    secret = client.post("/api/v1/keys", json={"name": "k"}).json()["secret"]
    # 1024 tokens de sortie max × 0,3/1k = 0,307 crédit réservé : refusé avec 0,0005
    assert gw.post("/v1/chat/completions", json=BODY, headers=auth(secret)).status_code == 402
    # avec max_tokens=1 la réservation est minuscule : accepté
    assert gw.post("/v1/chat/completions", json={**BODY, "max_tokens": 1}, headers=auth(secret)).status_code == 200


def test_no_pricing_means_not_usable(db, engine, key, gw):
    make_model(db, priced=False)
    r = gw.post("/v1/chat/completions", json=BODY, headers=auth(key))
    assert r.status_code == 503 and r.json()["error"]["code"] == "pricing_not_configured"
    assert engine.calls == []


def test_usage_not_reported_by_engine_is_estimated_and_flagged(db, engine, key, gw):
    make_model(db)
    engine.usage = Usage(None, None)
    assert gw.post("/v1/chat/completions", json=BODY, headers=auth(key)).status_code == 200
    g = db.scalar(select(Generation))
    assert g.usage_estimated is True and g.cost_micro > 0


def test_idempotency_key_prevents_double_charge(db, engine, key, gw, client):
    make_model(db)
    h = {**auth(key), "Idempotency-Key": "req-abcdef-01"}
    assert gw.post("/v1/chat/completions", json=BODY, headers=h).status_code == 200
    r = gw.post("/v1/chat/completions", json=BODY, headers=h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "idempotency_conflict"
    assert db.query(UsageRecord).count() == 1
    assert len(engine.calls) == 1


# ---------- streaming ----------

def test_streaming_is_billed_after_completion(db, engine, key, gw, client):
    make_model(db)
    gw.post("/v1/chat/completions", json={**BODY, "stream": True}, headers=auth(key))
    w = wallet_state(client)
    assert w["balance"] == pytest.approx(100 - 0.0027) and w["pending"] == 0


def test_stream_cut_midway_charges_partial_estimate(db, engine, key, gw, client):
    make_model(db)
    engine.mid_stream_error = EngineError("coupure")
    gw.post("/v1/chat/completions", json={**BODY, "stream": True}, headers=auth(key))
    g = db.scalar(select(Generation))
    assert g.status == "completed" and g.usage_estimated is True and g.cost_micro > 0
    assert wallet_state(client)["pending"] == 0


def test_stream_failing_before_any_output_is_free(db, engine, key, gw, client):
    make_model(db)
    engine.error = EngineUnavailableError("injoignable")
    assert gw.post("/v1/chat/completions", json={**BODY, "stream": True}, headers=auth(key)).status_code == 503
    assert wallet_state(client) == {"balance": 100.0, "pending": 0.0}
    assert db.scalar(select(Generation)).status == "failed"


# ---------- administration ----------

@pytest.fixture
def admin(app, db):
    c = TestClient(app, headers=ORIGIN)
    register(c, email="admin@example.com")
    db.scalar(select(User).where(User.email == "admin@example.com")).role = "admin"
    db.commit()
    return c


def test_admin_credit_requires_admin_and_is_idempotent(db, app, admin):
    user_client = TestClient(app, headers=ORIGIN)
    register(user_client, email="u@example.com")
    uid = db.scalar(select(User).where(User.email == "u@example.com")).id
    body = {"amount": "25.5", "reason": "Test"}
    assert user_client.post(f"/api/v1/admin/users/{uid}/credit", json=body,
                            headers={"Idempotency-Key": "abcdefgh"}).status_code == 403
    r1 = admin.post(f"/api/v1/admin/users/{uid}/credit", json=body, headers={"Idempotency-Key": "abcdefgh"})
    r2 = admin.post(f"/api/v1/admin/users/{uid}/credit", json=body, headers={"Idempotency-Key": "abcdefgh"})
    assert (r1.status_code, r2.status_code) == (201, 200)
    assert r1.json() == {"balance": 25.5, "replayed": False} and r2.json()["replayed"] is True
    assert user_client.get("/api/v1/wallet").json()["balance"] == 25.5
    assert admin.post(f"/api/v1/admin/users/{uid}/credit", json=body).status_code == 422  # clé obligatoire
    for bad in ({"amount": "0", "reason": "Test"}, {"amount": "-3", "reason": "Test"}, {"amount": "1", "reason": ""}):
        assert admin.post(f"/api/v1/admin/users/{uid}/credit", json=bad,
                          headers={"Idempotency-Key": "zzzzzzzz"}).status_code == 422


def test_frontend_cannot_credit_itself(client):
    register(client)
    assert client.post("/api/v1/wallet/top-up", json={"amount": 1000}).status_code == 404
    assert client.get("/api/v1/wallet").json()["balance"] == 0


def test_admin_pricing_roundtrip_and_public_exposure(db, app, admin):
    make_model(db, priced=False)
    listed = admin.get("/api/v1/admin/pricing").json()
    assert listed == [{"modelId": "dark-code-01", "modelName": "dark-code-01", "category": "code", "pricing": None}]
    r = admin.put("/api/v1/admin/pricing/models/dark-code-01",
                  json={"inputPer1kTokens": 0.2, "outputPer1kTokens": 0.6})
    assert r.status_code == 200 and r.json()["pricing"]["inputPer1kTokens"] == 0.2
    public = TestClient(app).get("/api/v1/models/dark-code-01").json()
    assert public["pricing"] == {"unit": "crédits", "inputPer1kTokens": 0.2, "outputPer1kTokens": 0.6}
    assert admin.put("/api/v1/admin/pricing/models/dark-code-01", json={"inputPer1kTokens": 1}).status_code == 422
    assert admin.put("/api/v1/admin/pricing/models/dark-code-01",
                     json={"inputPer1kTokens": -1, "outputPer1kTokens": 1}).status_code == 422
    assert admin.put("/api/v1/admin/pricing/models/inconnu", json={"inputPer1kTokens": 1, "outputPer1kTokens": 1}).status_code == 404


def test_unpriced_model_shows_no_price_publicly(db, app):
    make_model(db, priced=False)
    assert TestClient(app).get("/api/v1/models/dark-code-01").json()["pricing"] is None


def test_suspend_user_blocks_sessions_and_keys(db, app, admin, engine):
    make_model(db)
    u = TestClient(app, headers=ORIGIN)
    register(u, email="u@example.com")
    uid = db.scalar(select(User).where(User.email == "u@example.com")).id
    admin.post(f"/api/v1/admin/users/{uid}/credit", json={"amount": "5", "reason": "Test"},
               headers={"Idempotency-Key": "abcdefgh"})
    secret = u.post("/api/v1/keys", json={"name": "k"}).json()["secret"]
    gw = TestClient(app)
    assert gw.post("/v1/chat/completions", json=BODY, headers=auth(secret)).status_code == 200
    assert admin.patch(f"/api/v1/admin/users/{uid}/status", json={"status": "suspended"}).json()["status"] == "suspended"
    assert u.get("/api/v1/auth/me").status_code == 401
    assert gw.post("/v1/chat/completions", json=BODY, headers=auth(secret)).status_code == 401
    me = db.scalar(select(User).where(User.email == "admin@example.com")).id
    assert admin.patch(f"/api/v1/admin/users/{me}/status", json={"status": "suspended"}).status_code == 409


def test_admin_user_list_shows_balance_and_requests(db, app, admin, engine):
    make_model(db)
    u = TestClient(app, headers=ORIGIN)
    register(u, email="u@example.com")
    uid = db.scalar(select(User).where(User.email == "u@example.com")).id
    admin.post(f"/api/v1/admin/users/{uid}/credit", json={"amount": "5", "reason": "Test"},
               headers={"Idempotency-Key": "abcdefgh"})
    secret = u.post("/api/v1/keys", json={"name": "k"}).json()["secret"]
    TestClient(app).post("/v1/chat/completions", json=BODY, headers=auth(secret))
    row = next(x for x in admin.get("/api/v1/admin/users").json() if x["email"] == "u@example.com")
    assert row["requests"] == 1 and row["status"] == "active" and row["balance"] == pytest.approx(5 - 0.0027)


def test_release_stale_requires_admin(client, admin):
    register(client)
    assert client.post("/api/v1/admin/billing/release-stale").status_code in (401, 403)
    assert admin.post("/api/v1/admin/billing/release-stale").json() == {"released": 0}
