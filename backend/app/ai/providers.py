"""Hosted-LLM adapters behind one interface.

To add a provider, implement ``LLMProvider.stream`` and register it in ``get_llm_provider``.
Nothing else in the application knows which vendor is in use.
"""

import json
import logging
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

import httpx

from app.config import Settings

logger = logging.getLogger("flowsaathi.llm")


class LLMError(Exception):
    """Raised for any provider failure; the message is safe to log but never shown to users."""


class LLMProvider(ABC):
    name: str

    @abstractmethod
    def stream(self, system_prompt: str, messages: list[dict[str, str]]) -> AsyncIterator[str]:
        """Yield text deltas. ``messages`` use roles 'user' / 'assistant'."""


class OpenAIProvider(LLMProvider):
    name = "openai"

    def __init__(self, settings: Settings) -> None:
        from openai import AsyncOpenAI

        self.model = settings.openai_chat_model
        self.max_tokens = settings.llm_max_output_tokens
        self.temperature = settings.llm_temperature
        self.client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
            timeout=settings.llm_timeout_seconds,
        )

    async def stream(self, system_prompt: str, messages: list[dict[str, str]]) -> AsyncIterator[str]:
        kwargs: dict = {"max_completion_tokens": self.max_tokens}
        # Reasoning-family models only accept the default temperature.
        if not self.model.startswith(("gpt-5", "o1", "o3", "o4")):
            kwargs["temperature"] = self.temperature
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": system_prompt}, *messages],
                stream=True,
                **kwargs,
            )
            async for chunk in response:
                delta = chunk.choices[0].delta.content if chunk.choices else None
                if delta:
                    yield delta
        except Exception as exc:
            raise LLMError(f"OpenAI request failed: {type(exc).__name__}: {exc}") from exc


class GeminiProvider(LLMProvider):
    """Google Gemini via the public REST API (no SDK dependency)."""

    name = "gemini"
    base_url = "https://generativelanguage.googleapis.com/v1beta"

    def __init__(self, settings: Settings) -> None:
        self.api_key = settings.gemini_api_key
        self.model = settings.gemini_chat_model
        self.max_tokens = settings.llm_max_output_tokens
        self.temperature = settings.llm_temperature
        self.timeout = settings.llm_timeout_seconds

    async def stream(self, system_prompt: str, messages: list[dict[str, str]]) -> AsyncIterator[str]:
        body = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [
                {"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
                for m in messages
            ],
            "generationConfig": {
                "temperature": self.temperature,
                "maxOutputTokens": self.max_tokens,
            },
        }
        url = f"{self.base_url}/models/{self.model}:streamGenerateContent?alt=sse"
        headers = {"x-goog-api-key": self.api_key or "", "Content-Type": "application/json"}
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                async with client.stream("POST", url, headers=headers, json=body) as response:
                    if response.status_code >= 400:
                        detail = (await response.aread()).decode(errors="replace")[:300]
                        raise LLMError(f"Gemini HTTP {response.status_code}: {detail}")
                    async for line in response.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        payload = json.loads(line[5:].strip())
                        for candidate in payload.get("candidates", []):
                            for part in candidate.get("content", {}).get("parts", []):
                                if part.get("text"):
                                    yield part["text"]
        except LLMError:
            raise
        except Exception as exc:
            raise LLMError(f"Gemini request failed: {type(exc).__name__}: {exc}") from exc


def provider_status(settings: Settings) -> tuple[bool, str]:
    """(configured, human-readable reason). Used by the status endpoint and start-up logging."""
    if settings.llm_provider == "disabled":
        return False, "LLM_PROVIDER is 'disabled'. Set it to 'openai' or 'gemini' and add an API key."
    key = settings.openai_api_key if settings.llm_provider == "openai" else settings.gemini_api_key
    if not key:
        env = "OPENAI_API_KEY" if settings.llm_provider == "openai" else "GEMINI_API_KEY"
        return False, f"{env} is not set."
    return True, "ok"


def get_llm_provider(settings: Settings) -> LLMProvider | None:
    configured, _ = provider_status(settings)
    if not configured:
        return None
    return OpenAIProvider(settings) if settings.llm_provider == "openai" else GeminiProvider(settings)
