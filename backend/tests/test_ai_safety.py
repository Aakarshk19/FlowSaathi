import asyncio
import os
from uuid import uuid4

os.environ["JWT_SECRET_KEY"] = "test-secret-that-is-longer-than-thirty-two-chars"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_flowsaathi.db"

from fastapi.testclient import TestClient

from app.infrastructure.database import Base, engine
from app.main import app


def prepare_database() -> None:
    async def create_tables() -> None:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    asyncio.run(create_tables())


def test_urgent_message_returns_safety_event() -> None:
    prepare_database()
    email = f"chat-{uuid4()}@example.com"
    with TestClient(app) as client:
        token = client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "a-very-secure-test-password",
                "display_name": "Test",
            },
        ).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        conversation = client.post("/api/v1/conversations", headers=headers, json={}).json()
        response = client.post(
            f"/api/v1/conversations/{conversation['id']}/messages",
            headers=headers,
            json={"content": "I am fainting and have heavy bleeding"},
        )
    assert response.status_code == 200
    assert "event: safety" in response.text
    assert "urgent care" in response.text
