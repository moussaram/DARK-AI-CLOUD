import pytest
from sqlalchemy import select

from app.database.models import Generation
from app.tests.conftest import ORIGIN
from app.tests.test_code_ai import BODY, engine, gw, key, make_model  # noqa: F401


def test_playground_uses_session_and_bills_without_api_key(db, engine, key, client):
    make_model(db)
    r = client.post("/api/v1/playground/chat", json=BODY, headers=ORIGIN)
    assert r.status_code == 200 and r.json()["choices"][0]["message"]["content"]
    g = db.scalar(select(Generation))
    assert g.api_key_id is None and g.status == "completed" and g.cost_micro > 0
    assert client.get("/api/v1/wallet").json()["balance"] == pytest.approx(100 - g.cost_micro / 1_000_000)


def test_playground_requires_authentication(db, engine, gw):
    make_model(db)
    r = gw.post("/api/v1/playground/chat", json=BODY, headers=ORIGIN)
    assert r.status_code == 401 and r.json()["error"]["code"] == "not_authenticated"


def test_playground_refuses_cross_origin(db, engine, key, client):
    make_model(db)
    r = client.post("/api/v1/playground/chat", json=BODY, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403 and engine.calls == []
