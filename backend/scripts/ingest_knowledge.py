"""Build / refresh the semantic index from backend/knowledge/*.md.

    python -m scripts.ingest_knowledge            # sync (add new, remove stale)
    python -m scripts.ingest_knowledge --query "why is my period late"   # try a search

The first run downloads the embedding model (~90 MB for the default MiniLM model).
"""

import argparse

from app.ai.retrieval import get_retriever
from app.config import get_settings


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", help="Run a test search after indexing")
    args = parser.parse_args()

    settings = get_settings()
    retriever = get_retriever()
    stats = retriever.ensure_index()
    print(f"Knowledge directory: {settings.knowledge_dir}")
    print(f"Index sync: {stats}")
    if args.query:
        for chunk in retriever.search(args.query, []):
            print(f"\n[{chunk.n}] score={chunk.score}  {chunk.source_name} / {chunk.title} / {chunk.section}")
            print(chunk.content[:300].replace("\n", " "), "...")
        if not retriever.search(args.query, []):
            print("No chunk passed the similarity threshold.")


if __name__ == "__main__":
    main()
