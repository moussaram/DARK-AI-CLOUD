import logging

from sqlalchemy import func, select

from app.core.config import Settings
from app.core.security import verify_password
from app.database.models import AuditLog, User, Wallet
from app.services import admin_bootstrap as ab
from app.services.auth_service import register_user

PASSWORD = "Sup3r-Secret-Pass-9876"


def cfg(email="boss@example.com", password=PASSWORD, name="Chef"):
    return Settings(_env_file=None, admin_bootstrap_email=email, admin_bootstrap_name=name,
                    admin_bootstrap_password=password)


def count(db, role=None):
    q = select(func.count()).select_from(User)
    return db.scalar(q.where(User.role == role) if role else q)


def test_creates_admin_hashed(db):
    assert ab.bootstrap_admin(db, cfg()) == ab.CREATED
    user = db.scalar(select(User))
    assert user.role == "admin" and user.email == "boss@example.com"
    assert user.password_hash != PASSWORD and PASSWORD not in user.password_hash
    assert verify_password(PASSWORD, user.password_hash)
    assert db.scalar(select(Wallet).where(Wallet.user_id == user.id)) is not None
    audit = db.scalars(select(AuditLog).where(AuditLog.action == "admin.bootstrap")).all()
    assert len(audit) == 1 and PASSWORD not in str(audit[0].details)


def test_idempotent_across_restarts(db):
    assert ab.bootstrap_admin(db, cfg()) == ab.CREATED
    assert ab.bootstrap_admin(db, cfg()) == ab.ADMIN_EXISTS
    assert ab.bootstrap_admin(db, cfg(email="autre@example.com")) == ab.ADMIN_EXISTS
    assert count(db, "admin") == 1


def test_existing_admin_untouched(db):
    assert ab.bootstrap_admin(db, cfg()) == ab.CREATED
    before = db.scalar(select(User)).password_hash
    assert ab.bootstrap_admin(db, cfg(password="An0ther-Strong-Pass-1")) == ab.ADMIN_EXISTS
    assert db.scalar(select(User)).password_hash == before


def test_normal_user_never_promoted(db):
    register_user(db, name="Alice", email="boss@example.com", password="Alice-Strong-Pass-123")
    assert ab.bootstrap_admin(db, cfg()) == ab.EMAIL_IN_USE
    assert db.scalar(select(User)).role == "user"
    assert count(db) == 1


def test_not_configured_and_incomplete(db):
    assert ab.bootstrap_admin(db, Settings(_env_file=None)) == ab.NOT_CONFIGURED
    assert ab.bootstrap_admin(db, cfg(password=None)) == ab.INCOMPLETE
    assert ab.bootstrap_admin(db, cfg(email=None)) == ab.INCOMPLETE
    assert count(db) == 0


def test_weak_password_refused_and_never_logged(db, caplog):
    caplog.set_level(logging.DEBUG)
    assert ab.bootstrap_admin(db, cfg(password="abc")) == ab.INVALID
    assert count(db) == 0
    assert "abc" not in caplog.text.replace("password", "")


def test_password_never_logged_on_success(db, caplog):
    caplog.set_level(logging.DEBUG)
    ab.bootstrap_admin(db, cfg())
    assert PASSWORD not in caplog.text


def test_password_hidden_in_settings_repr():
    assert PASSWORD not in repr(cfg())


def test_no_public_route_creates_admin(client):
    paths = {getattr(r, "path", "") for r in client.app.routes}
    assert not any("bootstrap" in p for p in paths)
    assert not any("admin" in p and "create" in p for p in paths)
