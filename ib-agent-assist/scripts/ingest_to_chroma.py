from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))
load_dotenv(ROOT_DIR / ".env")

from backend.chroma_store import get_collection
from backend.embeddings import active_provider_name, embed_texts

DOCS_DIR = ROOT_DIR / "fake_docs" / "docs"
TARGET_WORDS = 340
OVERLAP_WORDS = 50


REQUIRED_FIELDS = {
    "doc_id",
    "title",
    "doc_type",
    "product",
    "region",
    "risk_level",
    "last_updated",
    "source",
    "text",
}


def chunk_text(text: str, target_words: int = TARGET_WORDS, overlap_words: int = OVERLAP_WORDS) -> list[str]:
    words = text.split()
    if not words:
        return []
    chunks: list[str] = []
    step = max(1, target_words - overlap_words)
    for start in range(0, len(words), step):
        piece = words[start : start + target_words]
        if not piece:
            break
        chunk = " ".join(piece)
        chunks.append(chunk)
        if start + target_words >= len(words):
            break
    return chunks


def load_docs() -> list[dict[str, Any]]:
    docs: list[dict[str, Any]] = []
    for fp in sorted(DOCS_DIR.glob("*.json")):
        data = json.loads(fp.read_text(encoding="utf-8"))
        missing = REQUIRED_FIELDS - set(data.keys())
        if missing:
            raise ValueError(f"Missing fields in {fp.name}: {sorted(missing)}")
        docs.append(data)
    return docs


def main() -> None:
    if not DOCS_DIR.exists():
        raise FileNotFoundError(f"Docs directory not found: {DOCS_DIR}. Run scripts/generate_fake_docs.py first.")

    t0 = time.perf_counter()
    docs = load_docs()
    collection = get_collection()

    all_ids: list[str] = []
    all_docs: list[str] = []
    all_metas: list[dict[str, Any]] = []

    for doc in docs:
        chunks = chunk_text(doc["text"])
        for idx, chunk in enumerate(chunks):
            rec_id = f"{doc['doc_id']}:{idx}"
            meta = {
                "doc_id": doc["doc_id"],
                "title": doc["title"],
                "doc_type": doc["doc_type"],
                "product": doc["product"],
                "region": doc["region"],
                "risk_level": doc["risk_level"],
                "last_updated": doc["last_updated"],
                "source": doc["source"],
                "chunk_index": idx,
                "snippet": chunk[:240],
                "text_len": len(chunk),
            }
            all_ids.append(rec_id)
            all_docs.append(chunk)
            all_metas.append(meta)

    vectors = embed_texts(all_docs)
    collection.upsert(ids=all_ids, documents=all_docs, metadatas=all_metas, embeddings=vectors)

    elapsed = time.perf_counter() - t0
    print(f"docs processed: {len(docs)}")
    print(f"chunks created: {len(all_docs)}")
    print(f"embedding provider used: {active_provider_name()}")
    print(f"ingestion duration: {elapsed:.2f}s")
    print(f"collection count after ingestion: {collection.count()}")
    print("Tip: run scripts/reset_chroma.py first if you want a clean reload.")


if __name__ == "__main__":
    main()