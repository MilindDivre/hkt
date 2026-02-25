from __future__ import annotations

from typing import Any

from .chroma_store import get_collection
from .embeddings import embed_one


def retrieve_evidence(query_text: str, k: int = 5, filters: dict | None = None) -> list[dict[str, Any]]:
    query = (query_text or "").strip()
    if not query:
        return []

    collection = get_collection()
    if collection.count() == 0:
        return []

    qvec = embed_one(query)
    result = collection.query(
        query_embeddings=[qvec],
        n_results=k,
        where=filters if filters else None,
        include=["documents", "metadatas", "distances"],
    )

    ids = (result.get("ids") or [[]])[0]
    docs = (result.get("documents") or [[]])[0]
    metas = (result.get("metadatas") or [[]])[0]
    distances = (result.get("distances") or [[]])[0]

    items: list[dict[str, Any]] = []
    for idx, rid in enumerate(ids):
        meta = metas[idx] if idx < len(metas) and metas[idx] else {}
        chunk_text = docs[idx] if idx < len(docs) else ""
        distance = distances[idx] if idx < len(distances) else None
        items.append(
            {
                "id": rid,
                "title": meta.get("title", "Untitled"),
                "snippet": meta.get("snippet") or chunk_text[:240],
                "source": meta.get("source", "kb:unknown"),
                "doc_type": meta.get("doc_type", "faq"),
                "product": meta.get("product", "retail"),
                "region": meta.get("region", "US"),
                "risk_level": meta.get("risk_level", "med"),
                "last_updated": meta.get("last_updated", ""),
                "distance": distance,
                "chunk_text": chunk_text[:600],
            }
        )
    return items