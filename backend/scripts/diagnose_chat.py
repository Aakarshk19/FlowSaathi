"""Time retrieval and LLM stages for a representative chat query.

Run from the repository root with:
    .venv\\Scripts\\python.exe -m scripts.diagnose_chat

or from backend/ with:
    ..\\.venv\\Scripts\\python.exe -m scripts.diagnose_chat
"""

import asyncio
import time

from app.ai.providers import get_llm_provider, provider_status
from app.ai.retrieval import get_retriever
from app.config import get_settings

QUESTION = "Is it normal to feel bloated before my period?"


def timed(label, fn):
    start = time.perf_counter()
    result = fn()
    print(f"{label:<38} {time.perf_counter() - start:6.2f}s", flush=True)
    return result


async def main():
    settings = get_settings()
    model = settings.gemini_chat_model if settings.llm_provider == "gemini" else settings.openai_chat_model
    print(f"provider: {settings.llm_provider} | model: {model}", flush=True)
    print(f"configured: {provider_status(settings)}", flush=True)

    retriever = get_retriever()
    timed("1. load model + sync index", retriever.ensure_index)
    hits = timed("2. search (first call)", lambda: retriever.search(QUESTION, []))
    timed("3. search (second call)", lambda: retriever.search(QUESTION, []))
    print(f"   hits: {len(hits)}", [(hit.title, hit.score) for hit in hits], flush=True)

    provider = get_llm_provider(settings)
    if provider is None:
        print("LLM not configured, stopping.", flush=True)
        return

    start = time.perf_counter()
    first_token = None
    reply = ""
    async for piece in provider.stream(
        "You are a helpful assistant. Answer in 2 sentences.",
        [{"role": "user", "content": QUESTION}],
    ):
        if first_token is None:
            first_token = time.perf_counter() - start
        reply += piece
    print(f"{'4. LLM first token':<38} {first_token or 0:6.2f}s", flush=True)
    print(f"{'5. LLM complete':<38} {time.perf_counter() - start:6.2f}s", flush=True)
    print("reply:", reply[:200].replace("\n", " "), flush=True)


if __name__ == "__main__":
    asyncio.run(main())
