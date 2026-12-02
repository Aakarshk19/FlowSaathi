"""Semantic retrieval: embed the question, search the vector store, keep only relevant chunks."""

import asyncio
import logging
import threading
from dataclasses import dataclass
from functools import lru_cache

from app.ai.embeddings import Embedder, SentenceTransformerEmbedder
from app.ai.knowledge import load_chunks, sync_index
from app.ai.vectorstore import ChromaVectorStore, VectorStore
from app.config import Settings, get_settings

logger = logging.getLogger("flowsaathi.retrieval")


@dataclass(frozen=True)
class RetrievedChunk:
    n: int  # 1-based citation number used in the prompt and the UI
    title: str
    section: str
    source_name: str
    source_url: str
    content: str
    score: float


def build_query(message: str, history: list[dict[str, str]]) -> str:
    """Short follow-ups ("what about the pain?") are searched together with the previous question."""
    if len(message.strip()) < 40:
        previous = [m["content"] for m in history if m["role"] == "user"]
        if previous:
            return f"{previous[-1][:300]} {message}"
    return message


def build_context(chunks: list[RetrievedChunk]) -> str:
    return "\n\n".join(
        f"[{c.n}] {c.source_name} — {c.title} ({c.section})\n{c.content}" for c in chunks
    )


class Retriever:
    def __init__(
        self,
        embedder: Embedder,
        store: VectorStore,
        settings: Settings,
    ) -> None:
        self.embedder = embedder
        self.store = store
        self.settings = settings
        self._ready = False
        self._lock = threading.Lock()

    def ensure_index(self) -> dict[str, int] | None:
        with self._lock:
            if self._ready:
                return None
            chunks = load_chunks(self.settings.knowledge_dir, self.settings.allowed_statuses)
            stats = sync_index(chunks, self.embedder, self.store)
            logger.info("Knowledge index ready: %s", stats)
            self._ready = True
            return stats

    def search(self, message: str, history: list[dict[str, str]]) -> list[RetrievedChunk]:
        self.ensure_index()
        query_vector = self.embedder.embed([build_query(message, history)])[0]
        hits = self.store.query(query_vector, self.settings.retrieval_top_k)
        relevant = [h for h in hits if h.score >= self.settings.retrieval_min_score]
        return [
            RetrievedChunk(
                n=i,
                title=h.metadata.get("title", ""),
                section=h.metadata.get("section", ""),
                source_name=h.metadata.get("source_name", ""),
                source_url=h.metadata.get("source_url", ""),
                content=h.text,
                score=round(h.score, 3),
            )
            for i, h in enumerate(relevant, start=1)
        ]

    async def asearch(self, message: str, history: list[dict[str, str]]) -> list[RetrievedChunk]:
        return await asyncio.to_thread(self.search, message, history)


@lru_cache
def get_retriever() -> Retriever:
    settings = get_settings()
    return Retriever(
        SentenceTransformerEmbedder(settings.embedding_model),
        ChromaVectorStore(settings.chroma_persist_directory, settings.embedding_model),
        settings,
    )
