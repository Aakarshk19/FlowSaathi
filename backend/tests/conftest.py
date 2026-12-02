import os
import tempfile
from pathlib import Path

# Must be set before the application is imported.
_db = Path(tempfile.mkdtemp()) / "test.db"
os.environ.update(
    ENVIRONMENT="test",
    DATABASE_URL=f"sqlite+aiosqlite:///{_db}",
    JWT_SECRET_KEY="test-secret-that-is-longer-than-thirty-two-chars",
    LLM_PROVIDER="disabled",
    FIELD_ENCRYPTION_KEY="",
)

import asyncio  # noqa: E402
from uuid import uuid4  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.infrastructure.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

PASSWORD = "a-very-secure-test-password"


@pytest.fixture(scope="session", autouse=True)
def _create_schema():
    async def create():
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    asyncio.run(create())


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def register(client: TestClient, name: str = "Test") -> dict:
    email = f"{name.lower()}-{uuid4().hex[:8]}@example.com"
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "display_name": name},
    )
    assert response.status_code == 201, response.text
    return {"email": email, "headers": {"Authorization": f"Bearer {response.json()['access_token']}"}}


@pytest.fixture
def user(client):
    return register(client)


@pytest.fixture
def other_user(client):
    return register(client, "Other")
