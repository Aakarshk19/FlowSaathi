import httpx
import pytest

from app.ai import providers
from app.ai.providers import GeminiProvider, LLMError, get_llm_provider, provider_status
from app.config import Settings


def settings(**kw) -> Settings:
    return Settings(_env_file=None, jwt_secret_key="x" * 40, **kw)


def test_unconfigured_providers_are_reported_not_faked():
    assert get_llm_provider(settings(llm_provider="disabled")) is None
    assert get_llm_provider(settings(llm_provider="openai")) is None
    assert provider_status(settings(llm_provider="gemini"))[1] == "GEMINI_API_KEY is not set."


def test_provider_selection():
    assert get_llm_provider(settings(llm_provider="gemini", gemini_api_key="k")).name == "gemini"
    assert get_llm_provider(settings(llm_provider="openai", openai_api_key="k")).name == "openai"


async def test_gemini_stream_parsing(monkeypatch):
    sse = (
        'data: {"candidates":[{"content":{"parts":[{"text":"Hello "}]}}]}\r\n\r\n'
        'data: {"candidates":[{"content":{"parts":[{"text":"there"}]}}]}\r\n\r\n'
    )
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["key"] = request.headers["x-goog-api-key"]
        seen["body"] = request.content.decode()
        return httpx.Response(200, content=sse.encode(), headers={"content-type": "text/event-stream"})

    real = httpx.AsyncClient
    monkeypatch.setattr(providers.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    provider = GeminiProvider(settings(llm_provider="gemini", gemini_api_key="secret-key"))
    text = "".join([d async for d in provider.stream("SYSTEM", [{"role": "user", "content": "hi"}])])
    assert text == "Hello there" and seen["key"] == "secret-key" and "SYSTEM" in seen["body"]


async def test_gemini_http_error_becomes_llm_error(monkeypatch):
    real = httpx.AsyncClient
    handler = lambda request: httpx.Response(429, content=b"quota")  # noqa: E731
    monkeypatch.setattr(providers.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    provider = GeminiProvider(settings(llm_provider="gemini", gemini_api_key="k"))
    with pytest.raises(LLMError):
        [d async for d in provider.stream("s", [{"role": "user", "content": "hi"}])]
