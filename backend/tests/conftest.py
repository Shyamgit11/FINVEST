"""Test settings are fixed before the app is imported. Set TEST_DATABASE_URL to use PostgreSQL."""

import os
import tempfile

_dir = tempfile.mkdtemp(prefix="finvest-tests-")
os.environ.update(
    ENVIRONMENT="test",
    DATABASE_URL=os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{_dir}/test.db",
    DATA_PROVIDER="demo",
    AI_PROVIDER="demo",
    EMBEDDING_PROVIDER="local",
    DEMO_AS_OF="2026-06-30",
    REDIS_URL="",
    LOG_LEVEL="CRITICAL",
)

import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from alembic import command  # noqa: E402
from app.database.session import SessionLocal  # noqa: E402
from app.models import User  # noqa: E402
from app.utils.cache import get_cache  # noqa: E402
from main import app  # noqa: E402

PASSWORD = "correct-horse-battery"


@pytest.fixture(scope="session", autouse=True)
def schema():
    """Build the schema through the real migrations."""
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    yield
    command.downgrade(config, "base")


@pytest.fixture(autouse=True)
def clean():
    get_cache().clear()
    yield
    with SessionLocal() as db:
        db.query(User).delete()
        db.commit()


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def client():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def register(client: TestClient, email: str = "ana@example.com") -> dict[str, str]:
    r = client.post(
        "/api/v1/auth/register", json={"email": email, "password": PASSWORD, "display_name": "Ana"}
    )
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def auth(client):
    return register(client)


@pytest.fixture
def guest(client):
    r = client.post("/api/v1/auth/demo")
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
