"""Loading the curated knowledge base from disk and keeping the vector index in sync with it."""

import logging
from pathlib import Path

from app.ai.chunking import Chunk, chunk_document, parse_document
from app.ai.embeddings import Embedder
from app.ai.vectorstore import VectorStore

logger = logging.getLogger("flowsaathi.knowledge")


def load_chunks(directory: str, allowed_statuses: set[str]) -> list[Chunk]:
    chunks: list[Chunk] = []
    for path in sorted(Path(directory).glob("*.md")):
        if path.name.lower().startswith("readme"):
            continue
        doc = parse_document(path.read_text(encoding="utf-8"), fallback_id=path.stem)
        if doc.status not in allowed_statuses:
            logger.info("Skipping %s (status=%s)", path.name, doc.status)
            continue
        chunks.extend(chunk_document(doc))
    return chunks


def sync_index(chunks: list[Chunk], embedder: Embedder, store: VectorStore) -> dict[str, int]:
    """Idempotent: embeds only new chunks and removes chunks that no longer exist on disk.

    Chunk ids are content hashes, so edited text is automatically re-embedded.
    """
    wanted = {chunk.id: chunk for chunk in chunks}
    existing = store.existing_ids()
    new = [wanted[i] for i in wanted if i not in existing]
    stale = [i for i in existing if i not in wanted]
    if new:
        store.upsert(new, embedder.embed([c.text for c in new]))
    store.delete(stale)
    return {"added": len(new), "removed": len(stale), "total": len(wanted)}
