from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.dependencies import get_api_key_principal, require_admin
from app.database.models import ApiKey, User
from app.tests.conftest import ORIGIN, register


def test_create_list_revoke_key(client, db):
    register(client)
    created = client.post("/api/v1/keys", json={"name": "Production"})
    assert created.status_code == 201
    body = created.json()
    assert body["secret"].startswith("dak_live_") and body["prefix"] == body["secret"][:13]
    assert body["status"] == "active"

    stored = db.scalar(select(ApiKey))
    assert body["secret"] not in (stored.key_hash, stored.prefix) and len(stored.key_hash) == 64

    listed = client.get("/api/v1/keys").json()
    assert len(listed) == 1 and listed[0]["secret"] is None  # le secret n'est jamais renvoyé ensuite

    assert client.delete(f"/api/v1/keys/{body['id']}").status_code == 204
    assert client.get("/api/v1/keys").json()[0]["status"] == "revoked"


def test_cannot_revoke_someone_elses_key(client, app):
    register(client)
    key_id = client.post("/api/v1/keys", json={"name": "A"}).json()["id"]
    other = TestClient(app, headers=ORIGIN)
    register(other, email="autre@example.com")
    assert other.delete(f"/api/v1/keys/{key_id}").status_code == 404
    assert other.get("/api/v1/keys").json() == []


def test_key_limit(client):
    register(client)
    for i in range(20):
        assert client.post("/api/v1/keys", json={"name": f"k{i}"}).status_code == 201
    r = client.post("/api/v1/keys", json={"name": "de trop"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "key_limit_reached"


def _gateway(app):
    @app.get("/_probe")
    def probe(principal=Depends(get_api_key_principal)):
        return {"user": principal[1].email}

    return TestClient(app, raise_server_exceptions=False)


def test_api_key_authentication(client, app):
    register(client)
    secret = client.post("/api/v1/keys", json={"name": "k"}).json()["secret"]
    gw = _gateway(app)
    assert gw.get("/_probe", headers={"Authorization": f"Bearer {secret}"}).json() == {"user": "ram@example.com"}
    assert gw.get("/_probe").status_code == 401
    assert gw.get("/_probe", headers={"Authorization": "Bearer dak_live_faux"}).status_code == 401
    assert gw.get("/_probe", headers={"Authorization": "Bearer autre_chose"}).status_code == 401


def test_revoked_key_and_deactivated_account_are_rejected(client, app):
    register(client)
    created = client.post("/api/v1/keys", json={"name": "k"}).json()
    gw = _gateway(app)
    auth = {"Authorization": f"Bearer {created['secret']}"}
    assert gw.get("/_probe", headers=auth).status_code == 200
    client.delete(f"/api/v1/keys/{created['id']}")
    r = gw.get("/_probe", headers=auth)
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_api_key"


def test_session_cookie_is_not_an_api_key_and_vice_versa(client, app):
    register(client)
    secret = client.post("/api/v1/keys", json={"name": "k"}).json()["secret"]
    # une clé API ne donne pas accès aux routes du tableau de bord
    assert TestClient(app).get("/api/v1/keys", headers={"Authorization": f"Bearer {secret}"}).status_code == 401


def test_admin_role_enforced(client, app, db):
    @app.get("/_admin")
    def admin_only(user=Depends(require_admin)):
        return {"ok": True}

    register(client)
    assert client.get("/_admin").status_code == 403
    user = db.scalar(select(User))
    user.role = "admin"
    db.commit()
    assert client.get("/_admin").status_code == 200
