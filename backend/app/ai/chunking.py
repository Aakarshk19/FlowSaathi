"""Knowledge documents -> retrievable chunks (pure Python).

Documents are Markdown files with a small front-matter block::

    ---
    id: heavy-periods
    title: Heavy periods
    source_name: NHS
    source_url: https://www.nhs.uk/conditions/heavy-periods/
    status: pending_review
    ---
    ## Section heading
    Paragraphs ...

Each ``##`` section becomes one or more chunks of at most ``max_chars`` characters. Every chunk is
prefixed with "<title> - <section>" so the embedding captures what the text is about.
"""

import hashlib
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class KnowledgeDocument:
    id: str
    title: str
    source_name: str
    source_url: str
    status: str
    body: str


@dataclass(frozen=True)
class Chunk:
    id: str
    doc_id: str
    title: str
    section: str
    text: str  # text that is embedded and shown to the LLM
    source_name: str
    source_url: str


_FRONT_MATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)
_SENTENCE = re.compile(r"(?<=[.!?])\s+")


def parse_document(raw: str, fallback_id: str) -> KnowledgeDocument:
    match = _FRONT_MATTER.match(raw)
    meta: dict[str, str] = {}
    body = raw
    if match:
        body = raw[match.end() :]
        for line in match.group(1).splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                meta[key.strip()] = value.strip()
    missing = [k for k in ("title", "source_name", "source_url") if not meta.get(k)]
    if missing:
        raise ValueError(f"Knowledge document {fallback_id!r} is missing front-matter: {missing}")
    return KnowledgeDocument(
        id=meta.get("id", fallback_id),
        title=meta["title"],
        source_name=meta["source_name"],
        source_url=meta["source_url"],
        status=meta.get("status", "pending_review"),
        body=body.strip(),
    )


def _split_long(text: str, max_chars: int) -> list[str]:
    """Split on sentence boundaries, carrying one sentence of overlap between pieces."""
    if len(text) <= max_chars:
        return [text]
    sentences = _SENTENCE.split(text)
    pieces: list[str] = []
    current: list[str] = []
    for sentence in sentences:
        candidate = " ".join([*current, sentence])
        if current and len(candidate) > max_chars:
            pieces.append(" ".join(current))
            current = [current[-1], sentence]
        else:
            current.append(sentence)
    if current:
        pieces.append(" ".join(current))
    return pieces


def chunk_document(doc: KnowledgeDocument, max_chars: int = 900) -> list[Chunk]:
    sections: list[tuple[str, str]] = []
    heading, lines = "Overview", []
    for line in doc.body.splitlines():
        if line.startswith("## "):
            if "".join(lines).strip():
                sections.append((heading, "\n".join(lines).strip()))
            heading, lines = line[3:].strip(), []
        elif not line.startswith("# "):
            lines.append(line)
    if "".join(lines).strip():
        sections.append((heading, "\n".join(lines).strip()))

    chunks: list[Chunk] = []
    for heading, content in sections:
        for index, piece in enumerate(_split_long(re.sub(r"\n{2,}", "\n", content), max_chars)):
            text = f"{doc.title} - {heading}\n{piece}"
            digest = hashlib.sha1(f"{doc.id}|{heading}|{index}|{text}".encode()).hexdigest()[:20]
            chunks.append(
                Chunk(digest, doc.id, doc.title, heading, text, doc.source_name, doc.source_url)
            )
    return chunks
