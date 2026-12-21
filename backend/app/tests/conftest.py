import os

import tempfile

os.environ["APP_ENV"] = "test"
os.environ["STORAGE_DIR"] = tempfile.mkdtemp(prefix="dak-test-storage-")
os.environ["PASSWORD_SCRYPT_LOG_N"] = "10"  # rapide pour les tests
os.environ["SECRET_KEY"] = "test-secret-key-test-secret-key-0123456789"
os.environ["CORS_ORIGINS"] = "http://localhost:3000"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_rate_limit_backend, get_runner, get_session_maker
from app.core.email import get_email_sender
from app.core.rate_limit import MemoryBackend
from app.workers.runner import InlineRunner
from app.database import models  # noqa: F401
from app.database.base import Base
from app.database.session import get_db
from app.main import create_app

ORIGIN = {"Origin": "http://localhost:3000"}


class CapturingSender:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    def send_password_reset(self, to: str, link: str) -> None:
        self.sent.append((to, link))


@pytest.fixture
def db_factory():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture
def db(db_factory):
    session = db_factory()
    yield session
    session.close()


@pytest.fixture
def sender() -> CapturingSender:
    return CapturingSender()


@pytest.fixture
def app(db_factory, sender):
    application = create_app()
    backend = MemoryBackend()

    def _db():
        session = db_factory()
        try:
            yield session
        finally:
            session.close()

    application.dependency_overrides[get_db] = _db
    application.dependency_overrides[get_rate_limit_backend] = lambda: backend
    application.dependency_overrides[get_session_maker] = lambda: db_factory
    application.dependency_overrides[get_runner] = lambda: InlineRunner()
    application.dependency_overrides[get_email_sender] = lambda: sender
    return application


@pytest.fixture
def client(app) -> TestClient:
    return TestClient(app, headers=ORIGIN, raise_server_exceptions=False)


@pytest.fixture
def anon_client(app) -> TestClient:
    """Client sans en-tête Origin (simule un appel hors navigateur)."""
    return TestClient(app, raise_server_exceptions=False)


def register(client: TestClient, email: str = "ram@example.com", password: str = "motdepasse1", name: str = "Ram"):
    return client.post("/api/v1/auth/register", json={"name": name, "email": email, "password": password})
