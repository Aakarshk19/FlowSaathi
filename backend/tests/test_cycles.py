import asyncio
import os
from uuid import uuid4

os.environ["JWT_SECRET_KEY"] = "test-secret-that-is-longer-than-thirty-two-chars"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_flowsaathi.db"

from fastapi.testclient import TestClient

from app.infrastructure.database import Base, engine
from app.main import app


def test_cycle_prediction_uses_history() -> None:
    async def setup() -> None:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    asyncio.run(setup())
    with TestClient(app) as client:
        email = f"cycle-{uuid4()}@example.com"
        token = client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "a-very-secure-test-password",
                "display_name": "Test",
            },
        ).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        client.post("/api/v1/cycles", headers=headers, json={"start_date": "2026-01-01"})
        client.post("/api/v1/cycles", headers=headers, json={"start_date": "2026-01-30"})
        prediction = client.get("/api/v1/predictions/cycle", headers=headers)
    assert prediction.status_code == 200
    assert prediction.json()["next_period"] == "2026-02-28"
    assert prediction.json()["confidence"] > 0
