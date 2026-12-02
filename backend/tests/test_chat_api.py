"""Chat endpoints with a fake LLM and a fake retriever (no network, no model downloads)."""

import json

import pytest

from app.ai.providers import LLMProvider
from app.ai.retrieval import RetrievedChunk
from app.api.routes import chat as chat_routes


class FakeProvider(LLMProvider):
    name = "fake"

    def __init__(self):
        self.system_prompts = []

    async def stream(self, system_prompt, messages):
        self.system_prompts.append(system_prompt)
        for piece in ("Periods are ", "normal [1]."):
            yield piece


class FakeRetriever:
    async def asearch(self, message, history):
        return [
            RetrievedChunk(1, "Heavy periods", "Signs", "NHS", "https://www.nhs.uk/conditions/heavy-periods/", "text", 0.8)
        ]


@pytest.fixture
def fake_llm(monkeypatch):
    provider = FakeProvider()
    monkeypatch.setattr(chat_routes, "get_llm_provider", lambda settings: provider)
    monkeypatch.setattr(chat_routes, "get_retriever", lambda: FakeRetriever())
    return provider


def parse_sse(text: str) -> list[tuple[str, dict]]:
    events = []
    for block in text.strip().split("\n\n"):
        lines = block.splitlines()
        events.append((lines[0].removeprefix("event: "), json.loads(lines[1].removeprefix("data: "))))
    return events


def new_conversation(client, headers):
    return client.post("/api/v1/conversations", headers=headers, json={}).json()["id"]


def test_answer_streams_with_sources_and_is_saved(client, user, fake_llm):
    cid = new_conversation(client, user["headers"])
    response = client.post(f"/api/v1/conversations/{cid}/messages", headers=user["headers"], json={"content": "How long is a normal period?"})
    events = parse_sse(response.text)
    names = [name for name, _ in events]
    assert names[0] == "meta" and names[-1] == "done" and "sources" in names
    assert "".join(p["content"] for n, p in events if n == "delta") == "Periods are normal [1]."
    assert "heavy-periods" in json.dumps(events)
    assert "SOURCES (approved knowledge base)" in fake_llm.system_prompts[0]

    detail = client.get(f"/api/v1/conversations/{cid}", headers=user["headers"]).json()
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant"]
    assert detail["messages"][1]["sources"][0]["name"] == "NHS"
    assert detail["title"].startswith("How long is a normal period")  # auto-title


def test_personalisation_can_be_switched_off(client, user, fake_llm):
    client.post("/api/v1/cycles", headers=user["headers"], json={"start_date": "2026-10-01"})
    cid = new_conversation(client, user["headers"])
    client.post(f"/api/v1/conversations/{cid}/messages", headers=user["headers"], json={"content": "Why do I feel tired?"})
    assert "USER'S OWN LOGS" in fake_llm.system_prompts[-1]
    client.patch("/api/v1/me", headers=user["headers"], json={"personalize_chat": False})
    client.post(f"/api/v1/conversations/{cid}/messages", headers=user["headers"], json={"content": "And why am I hungry?"})
    assert "USER'S OWN LOGS" not in fake_llm.system_prompts[-1]


def test_emergency_message_never_reaches_the_llm(client, user, fake_llm):
    cid = new_conversation(client, user["headers"])
    response = client.post(f"/api/v1/conversations/{cid}/messages", headers=user["headers"], json={"content": "I am fainting and have heavy bleeding"})
    events = parse_sse(response.text)
    assert "safety" in [n for n, _ in events]
    assert fake_llm.system_prompts == []
    saved = client.get(f"/api/v1/conversations/{cid}", headers=user["headers"]).json()["messages"]
    assert saved[-1]["role"] == "assistant" and "urgent" in saved[-1]["content"].lower()


def test_unconfigured_llm_is_reported_honestly(client, user):
    cid = new_conversation(client, user["headers"])
    response = client.post(f"/api/v1/conversations/{cid}/messages", headers=user["headers"], json={"content": "What is ovulation?"})
    events = parse_sse(response.text)
    assert [n for n, _ in events if n == "error"] and "delta" not in [n for n, _ in events]


def test_conversation_management_and_isolation(client, user, other_user):
    cid = new_conversation(client, user["headers"])
    assert client.get(f"/api/v1/conversations/{cid}", headers=other_user["headers"]).status_code == 404
    assert client.post(f"/api/v1/conversations/{cid}/messages", headers=other_user["headers"], json={"content": "hi"}).status_code == 404
    assert client.patch(f"/api/v1/conversations/{cid}", headers=user["headers"], json={"title": "Cramps"}).json()["title"] == "Cramps"
    assert len(client.get("/api/v1/conversations", headers=user["headers"]).json()) == 1
    assert client.delete(f"/api/v1/conversations/{cid}", headers=other_user["headers"]).status_code == 404
    assert client.delete(f"/api/v1/conversations/{cid}", headers=user["headers"]).status_code == 204
    assert client.get("/api/v1/conversations", headers=user["headers"]).json() == []


def test_message_validation(client, user):
    cid = new_conversation(client, user["headers"])
    for content in ("", "   ", "x" * 5000):
        assert client.post(f"/api/v1/conversations/{cid}/messages", headers=user["headers"], json={"content": content}).status_code == 422
