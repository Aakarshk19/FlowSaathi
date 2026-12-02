"""RAG pipeline tests with a deterministic fake embedder and an in-memory cosine store."""

import hashlib
import math
import re
from types import SimpleNamespace

from app.ai.chunking import chunk_document, parse_document
from app.ai.orchestrator import build_system_prompt
from app.ai.retrieval import Retriever, RetrievedChunk, build_context, build_query
from app.ai.vectorstore import ScoredChunk

DOC = """---
id: heavy
title: Heavy periods
source_name: NHS
source_url: https://example.org/heavy
status: pending_review
---
# Heavy periods
## Signs
Changing a pad every hour or passing large clots can mean periods are heavy.
## Treatment
A doctor can suggest tranexamic acid or hormonal treatment.
"""


class BagOfWordsEmbedder:
    """2048-dim hashed bag-of-words, L2-normalised: similar words => higher cosine similarity."""

    model_name = "fake-bow"

    def embed(self, texts):
        vectors = []
        for text in texts:
            vec = [0.0] * 2048
            for word in re.findall(r"[a-z]+", text.lower()):
                vec[int(hashlib.md5(word.encode()).hexdigest(), 16) % 2048] += 1.0
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            vectors.append([v / norm for v in vec])
        return vectors


class MemoryStore:
    def __init__(self):
        self.rows = {}

    def existing_ids(self):
        return set(self.rows)

    def upsert(self, chunks, embeddings):
        for chunk, vector in zip(chunks, embeddings, strict=True):
            self.rows[chunk.id] = (chunk, vector)

    def delete(self, ids):
        for i in ids:
            self.rows.pop(i, None)

    def query(self, embedding, k):
        scored = [
            ScoredChunk(c.id, c.text, sum(a * b for a, b in zip(embedding, v, strict=True)),
                        {"title": c.title, "section": c.section, "source_name": c.source_name, "source_url": c.source_url})
            for c, v in self.rows.values()
        ]
        return sorted(scored, key=lambda s: s.score, reverse=True)[:k]


def make_retriever(tmp_dir, min_score=0.2):
    (tmp_dir / "heavy.md").write_text(DOC, encoding="utf-8")
    (tmp_dir / "other.md").write_text(
        DOC.replace("id: heavy", "id: pcos").replace("Heavy periods", "Ovulation timing")
        .replace("Changing a pad every hour or passing large clots can mean periods are heavy.",
                 "Ovulation happens about fourteen days before the next period begins."),
        encoding="utf-8",
    )
    settings = SimpleNamespace(knowledge_dir=str(tmp_dir), allowed_statuses={"pending_review"}, retrieval_top_k=3, retrieval_min_score=min_score)
    return Retriever(BagOfWordsEmbedder(), MemoryStore(), settings)


def test_parse_and_chunk_document():
    doc = parse_document(DOC, "fallback")
    chunks = chunk_document(doc)
    assert doc.id == "heavy" and [c.section for c in chunks] == ["Signs", "Treatment"]
    assert chunks[0].text.startswith("Heavy periods - Signs\n") and chunks[0].source_name == "NHS"
    assert len({c.id for c in chunks}) == 2


def test_long_sections_are_split_with_overlap():
    body = " ".join(f"Sentence number {i} about periods." for i in range(60))
    doc = parse_document(DOC.split("# Heavy periods")[0] + "## Long\n" + body, "x")
    chunks = chunk_document(doc, max_chars=300)
    assert len(chunks) > 3 and all(len(c.text) < 420 for c in chunks)
    assert "Sentence number 0" in chunks[0].text


def test_front_matter_is_required():
    try:
        parse_document("## no front matter", "x")
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_sync_index_is_idempotent_and_removes_stale(tmp_path):
    retriever = make_retriever(tmp_path)
    first = retriever.ensure_index()
    assert first["added"] == 4 and first["removed"] == 0
    retriever._ready = False
    assert retriever.ensure_index()["added"] == 0
    (tmp_path / "other.md").unlink()
    retriever._ready = False
    assert retriever.ensure_index() == {"added": 0, "removed": 2, "total": 2}


def test_search_ranks_relevant_chunk_first_and_applies_threshold(tmp_path):
    retriever = make_retriever(tmp_path)
    hits = retriever.search("when does ovulation happen before my next period", [])
    assert hits and hits[0].title == "Ovulation timing" and hits[0].n == 1
    assert retriever.search("quantum chromodynamics lagrangian", []) == []  # nothing relevant -> no sources


def test_statuses_are_filtered(tmp_path):
    retriever = make_retriever(tmp_path)
    retriever.settings.allowed_statuses = {"approved"}
    assert retriever.ensure_index()["total"] == 0


def test_follow_up_questions_use_previous_turn():
    history = [{"role": "user", "content": "Why are my periods so heavy?"}, {"role": "assistant", "content": "..."}]
    assert "heavy" in build_query("what about the pain?", history)
    assert build_query("A long, fully self-contained question about ovulation timing please", history).startswith("A long")


def test_prompt_contains_sources_context_and_caution():
    chunks = [RetrievedChunk(1, "Heavy periods", "Signs", "NHS", "https://x", "Pad every hour.", 0.7)]
    prompt = build_system_prompt(chunks, "- Today is cycle day 3.", "Recommend a doctor.")
    assert "[1] NHS" in prompt and "Pad every hour." in prompt and "cycle day 3" in prompt and "EXTRA CAUTION" in prompt
    assert "none were found" in build_system_prompt([], None, None)
    assert build_context(chunks).startswith("[1] NHS")
