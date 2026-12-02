"""Vector storage behind a small interface. ChromaDB (cosine space) is the production adapter."""

import hashlib
from dataclasses import dataclass
from typing import Protocol

from app.ai.chunking import Chunk


@dataclass(frozen=True)
class ScoredChunk:
    chunk_id: str
    text: str
    score: float  # cosine similarity in [-1, 1]; higher is closer
    metadata: dict


class VectorStore(Protocol):
    def existing_ids(self) -> set[str]: ...
    def upsert(self, chunks: list[Chunk], embeddings: list[list[float]]) -> None: ...
    def delete(self, ids: list[str]) -> None: ...
    def query(self, embedding: list[float], k: int) -> list[ScoredChunk]: ...


class ChromaVectorStore:
    def __init__(self, persist_directory: str, embedding_model: str) -> None:
        import chromadb
        from chromadb.config import Settings as ChromaSettings

        # One collection per embedding model: vectors from different models are not comparable.
        slug = hashlib.sha1(embedding_model.encode()).hexdigest()[:10]
        self._client = chromadb.PersistentClient(
            path=persist_directory, settings=ChromaSettings(anonymized_telemetry=False)
        )
        self._collection = self._client.get_or_create_collection(
            name=f"knowledge_{slug}", metadata={"hnsw:space": "cosine"}
        )

    def existing_ids(self) -> set[str]:
        return set(self._collection.get(include=[])["ids"])

    def upsert(self, chunks: list[Chunk], embeddings: list[list[float]]) -> None:
        if not chunks:
            return
        self._collection.upsert(
            ids=[c.id for c in chunks],
            embeddings=embeddings,
            documents=[c.text for c in chunks],
            metadatas=[
                {
                    "doc_id": c.doc_id,
                    "title": c.title,
                    "section": c.section,
                    "source_name": c.source_name,
                    "source_url": c.source_url,
                }
                for c in chunks
            ],
        )

    def delete(self, ids: list[str]) -> None:
        if ids:
            self._collection.delete(ids=ids)

    def query(self, embedding: list[float], k: int) -> list[ScoredChunk]:
        count = self._collection.count()
        if count == 0:
            return []
        result = self._collection.query(
            query_embeddings=[embedding],
            n_results=min(k, count),
            include=["documents", "metadatas", "distances"],
        )
        return [
            ScoredChunk(chunk_id=cid, text=doc, score=1.0 - float(dist), metadata=meta)
            for cid, doc, meta, dist in zip(
                result["ids"][0],
                result["documents"][0],
                result["metadatas"][0],
                result["distances"][0],
                strict=True,
            )
        ]
