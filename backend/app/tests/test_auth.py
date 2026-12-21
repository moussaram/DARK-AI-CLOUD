from sqlalchemy import select

from app.core.security import verify_password
from app.database.models import AuditLog, User
from app.tests.conftest import ORIGIN, register


def test_register_login_me_logout(client):
    r = register(client)
    assert r.status_code == 201
    body = r.json()
    assert body["email"] == "ram@example.com" and body["role"] == "user" and "createdAt" in body
    assert "password" not in str(body).lower()
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie

    assert client.get("/api/v1/auth/me").json()["email"] == "ram@example.com"
    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401

    r = client.post("/api/v1/auth/login", json={"email": "RAM@example.com ", "password": "motdepasse1"})
    assert r.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200


def test_password_stored_hashed_and_role_is_user(client, db):
    register(client)
    user = db.scalar(select(User))
    assert user.password_hash.startswith("scrypt$") and verify_password("motdepasse1", user.password_hash)
    assert user.role == "user"


def test_register_cannot_choose_role(client, db):
    r = client.post("/api/v1/auth/register",
                    json={"name": "Eve", "email": "eve@example.com", "password": "motdepasse1", "role": "admin"})
    assert r.status_code == 201 and r.json()["role"] == "user"


def test_duplicate_email_and_validation(client):
    register(client)
    assert register(client).status_code == 409
    assert register(client, email="pas-un-mail").status_code == 422
    assert register(client, email="b@example.com", password="court1").status_code == 422
    assert register(client, email="c@example.com", password="uniquementlettres").status_code == 422


def test_wrong_password_and_unknown_email_look_identical(client):
    register(client)
    a = client.post("/api/v1/auth/login", json={"email": "ram@example.com", "password": "mauvais123"})
    b = client.post("/api/v1/auth/login", json={"email": "inconnu@example.com", "password": "mauvais123"})
    assert a.status_code == b.status_code == 401
    assert a.json()["error"]["message"] == b.json()["error"]["message"]


def test_login_rate_limited(client):
    for _ in range(10):
        client.post("/api/v1/auth/login", json={"email": "x@example.com", "password": "mauvais123"})
    r = client.post("/api/v1/auth/login", json={"email": "x@example.com", "password": "mauvais123"})
    assert r.status_code == 429 and r.json()["error"]["code"] == "rate_limit_exceeded"


def test_csrf_origin_required_on_unsafe_requests(client, anon_client):
    r = anon_client.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "motdepasse1"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "origin_not_allowed"
    r = anon_client.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "x"},
                         headers={"Origin": "http://evil.example"})
    assert r.status_code == 403


def test_protected_routes_need_session(client):
    for method, path in [("get", "/api/v1/auth/me"), ("get", "/api/v1/keys"), ("delete", "/api/v1/account")]:
        assert getattr(client, method)(path).status_code == 401


def test_forgot_and_reset_password_flow(client, sender, db):
    register(client)
    known = client.post("/api/v1/auth/forgot-password", json={"email": "ram@example.com"})
    unknown = client.post("/api/v1/auth/forgot-password", json={"email": "personne@example.com"})
    assert known.status_code == unknown.status_code == 202 and known.json() == unknown.json()
    assert len(sender.sent) == 1
    token = sender.sent[0][1].split("token=")[1]

    # le jeton n'est pas stocké en clair
    from app.database.models import PasswordResetToken
    assert db.scalar(select(PasswordResetToken)).token_hash != token

    assert client.post("/api/v1/auth/reset-password", json={"token": token, "password": "nouveau1234"}).status_code == 204
    assert client.post("/api/v1/auth/reset-password", json={"token": token, "password": "encore12345"}).status_code == 400
    assert client.get("/api/v1/auth/me").status_code == 401  # anciennes sessions révoquées
    ok = client.post("/api/v1/auth/login", json={"email": "ram@example.com", "password": "nouveau1234"})
    assert ok.status_code == 200


def test_reset_with_garbage_token(client):
    r = client.post("/api/v1/auth/reset-password", json={"token": "x" * 30, "password": "nouveau1234"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_reset_token"


def test_change_password_keeps_current_session_only(client, app):
    from fastapi.testclient import TestClient
    register(client)
    other = TestClient(app, headers=ORIGIN)
    other.post("/api/v1/auth/login", json={"email": "ram@example.com", "password": "motdepasse1"})
    assert other.get("/api/v1/auth/me").status_code == 200

    bad = client.put("/api/v1/account/password", json={"currentPassword": "faux12345", "newPassword": "nouveau1234"})
    assert bad.status_code == 401
    ok = client.put("/api/v1/account/password", json={"currentPassword": "motdepasse1", "newPassword": "nouveau1234"})
    assert ok.status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 200
    assert other.get("/api/v1/auth/me").status_code == 401


def test_update_profile_and_email_conflict(client, app):
    from fastapi.testclient import TestClient
    register(client)
    other = TestClient(app, headers=ORIGIN)
    register(other, email="autre@example.com")
    r = client.put("/api/v1/account/profile", json={"name": "Moussa", "email": "autre@example.com"})
    assert r.status_code == 409
    r = client.put("/api/v1/account/profile", json={"name": "Moussa", "email": "moussa@example.com"})
    assert r.status_code == 200 and r.json()["name"] == "Moussa"


def test_delete_account_deactivates_and_blocks_login(client):
    register(client)
    assert client.delete("/api/v1/account").status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401
    r = client.post("/api/v1/auth/login", json={"email": "ram@example.com", "password": "motdepasse1"})
    assert r.status_code == 401


def test_audit_log_has_no_secrets(client, db):
    register(client)
    client.post("/api/v1/auth/login", json={"email": "ram@example.com", "password": "motdepasse1"})
    actions = {a.action for a in db.scalars(select(AuditLog))}
    assert {"user.register", "user.login"} <= actions
    assert "motdepasse1" not in str([a.details for a in db.scalars(select(AuditLog))])
