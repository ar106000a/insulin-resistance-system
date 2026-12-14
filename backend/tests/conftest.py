"""Test configuration: isolated SQLite database, real trained model, no external services."""
import os
import tempfile
import uuid
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="ir-tests-"))
os.environ.update({
    "ENV": "test",
    "DATABASE_URL": f"sqlite:///{_TMP / 'test.db'}",
    "AUTO_MIGRATE": "true",          # exercise the Alembic migrations too
    "REDIS_URL": "",
    "CELERY_BROKER_URL": "",
    "BCRYPT_ROUNDS": "4",            # fast hashing in tests only
    "AUTH_RATE_LIMIT_PER_MINUTE": "10000",
    "LOG_LEVEL": "WARNING",
})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.cache import cache  # noqa: E402
from app.main import app  # noqa: E402

PASSWORD = "Secure123"


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _fresh_cache():
    cache.backend.clear()
    yield


def unique_email(prefix: str = "user") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}@test.app"


def register(client, **overrides) -> dict:
    body = {"name": "Test Patient", "email": unique_email(), "password": PASSWORD,
            "age": 30, "gender": "female", "contact_number": "+92 300 1112223"}
    body.update(overrides)
    r = client.post("/api/auth/register", json=body)
    assert r.status_code == 201, r.text
    data = r.json()
    data["headers"] = {"Authorization": f"Bearer {data['access_token']}"}
    data["password"] = body["password"]
    return data


@pytest.fixture
def patient(client):
    return register(client)


@pytest.fixture
def admin(client):
    from app.cli import create_admin
    email = unique_email("admin")
    create_admin(email, "Ops Admin", "AdminPass1")
    r = client.post("/api/auth/login", json={"email": email, "password": "AdminPass1"})
    assert r.status_code == 200, r.text
    return {"headers": {"Authorization": f"Bearer {r.json()['access_token']}"}, "email": email}


HEALTHY = {"age": 25, "weight_kg": 55, "height_cm": 165, "glucose": 85, "family_history": False}
MEDIUM = {"age": 25, "weight_kg": 75, "height_cm": 165, "glucose": 115, "family_history": True}
HIGH = {"age": 55, "weight_kg": 95, "height_cm": 165, "glucose": 160, "family_history": True}
