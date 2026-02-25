from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Protocol

import chromadb
import numpy as np
from chromadb.api.models.Collection import Collection
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


class RagSearchEngine(Protocol):
    def search(self, query: str, top_k: int = 3) -> list[dict]:
        ...


def confidence(score: float) -> str:
    if score >= 0.22:
        return "high"
    if score >= 0.1:
        return "medium"
    return "low"


class TfidfRagEngine:
    def __init__(self, kb_path: Path):
        self.kb_path = kb_path
        self.docs = self._load_docs()
        corpus = [doc["content"] for doc in self.docs]
        self.vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        self.doc_vectors = self.vectorizer.fit_transform(corpus) if corpus else None

    def _load_docs(self) -> list[dict]:
        with self.kb_path.open("r", encoding="utf-8") as f:
            return json.load(f)

    def search(self, query: str, top_k: int = 3) -> list[dict]:
        if not query.strip() or self.doc_vectors is None:
            return []
        query_vec = self.vectorizer.transform([query])
        scores = cosine_similarity(query_vec, self.doc_vectors)[0]
        ranked_idx = np.argsort(scores)[::-1][:top_k]
        results = []
        for idx in ranked_idx:
            score = float(scores[idx])
            if score <= 0:
                continue
            doc = self.docs[idx]
            snippet = doc["content"][:220].strip()
            distance = max(0.0, 1.0 - score)
            results.append(
                {
                    "id": doc.get("id", f"kb-{idx + 1:03d}"),
                    "title": doc["title"],
                    "score": round(score, 3),
                    "distance": round(distance, 3),
                    "snippet": f"{snippet}...",
                    "confidence": confidence(score),
                    "doc_type": doc.get("doc_type", "faq"),
                    "product": doc.get("product", "retail"),
                    "region": doc.get("region", "US"),
                    "risk_level": doc.get("risk_level", "med"),
                    "source": doc.get("source", doc.get("id", f"kb:{idx + 1:03d}")),
                    "last_updated": doc.get("last_updated", ""),
                }
            )
        return results


class ChromaRagEngine:
    def __init__(self, kb_path: Path, persist_dir: Path, collection_name: str = "contact_center_kb"):
        self.kb_path = kb_path
        self.docs = self._load_docs()
        self.vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        self.client, self.collection = self._init_collection(persist_dir=persist_dir, collection_name=collection_name)
        self._index_docs()

    def _init_collection(self, persist_dir: Path, collection_name: str) -> tuple[chromadb.PersistentClient, Collection]:
        persist_dir.mkdir(parents=True, exist_ok=True)

        def _build() -> tuple[chromadb.PersistentClient, Collection]:
            client = chromadb.PersistentClient(path=str(persist_dir))
            try:
                client.delete_collection(collection_name)
            except Exception:
                pass
            collection = client.get_or_create_collection(name=collection_name, metadata={"hnsw:space": "cosine"})
            return client, collection

        try:
            return _build()
        except Exception as exc:
            if "_type" not in str(exc):
                raise
            # Recover from legacy/corrupt local chroma metadata by rebuilding persisted dir.
            shutil.rmtree(persist_dir, ignore_errors=True)
            persist_dir.mkdir(parents=True, exist_ok=True)
            return _build()

    def _load_docs(self) -> list[dict]:
        with self.kb_path.open("r", encoding="utf-8") as f:
            return json.load(f)

    def _embed(self, text: str) -> list[float]:
        vector = self.vectorizer.transform([text]).toarray()[0]
        return vector.astype(np.float32).tolist()

    def _index_docs(self) -> None:
        ids = [doc["id"] for doc in self.docs]
        documents = [doc["content"] for doc in self.docs]
        metadatas = [
            {
                "id": doc.get("id"),
                "title": doc["title"],
                "category": doc.get("category", "general"),
                "doc_type": doc.get("doc_type", "faq"),
                "product": doc.get("product", "retail"),
                "region": doc.get("region", "US"),
                "risk_level": doc.get("risk_level", "med"),
                "source": doc.get("source", doc.get("id", "kb:unknown")),
                "last_updated": doc.get("last_updated", ""),
            }
            for doc in self.docs
        ]
        doc_vectors = self.vectorizer.fit_transform(documents).toarray()
        embeddings = [vec.astype(np.float32).tolist() for vec in doc_vectors]
        self.collection.upsert(ids=ids, documents=documents, metadatas=metadatas, embeddings=embeddings)

    def search(self, query: str, top_k: int = 3) -> list[dict]:
        if not query.strip():
            return []
        query_embedding = self._embed(query)
        result = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            include=["documents", "metadatas", "distances"],
        )
        documents = result.get("documents", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]

        items: list[dict] = []
        for document, metadata, distance in zip(documents, metadatas, distances):
            similarity = max(0.0, 1.0 - float(distance))
            snippet = document[:220].strip()
            items.append(
                {
                    "id": metadata.get("id", "kb:unknown"),
                    "title": metadata.get("title", "KB Source"),
                    "score": round(similarity, 3),
                    "distance": round(float(distance), 3),
                    "snippet": f"{snippet}...",
                    "confidence": confidence(similarity),
                    "doc_type": metadata.get("doc_type", "faq"),
                    "product": metadata.get("product", "retail"),
                    "region": metadata.get("region", "US"),
                    "risk_level": metadata.get("risk_level", "med"),
                    "source": metadata.get("source", "kb:unknown"),
                    "last_updated": metadata.get("last_updated", ""),
                }
            )
        return items


rag_engine: RagSearchEngine | None = None


def init_rag_engine(kb_path: Path, backend: str = "chroma", persist_dir: Path | None = None) -> RagSearchEngine:
    global rag_engine
    backend_normalized = backend.strip().lower()
    if backend_normalized == "chroma":
        chroma_dir = persist_dir or (kb_path.parent / ".chroma")
        try:
            rag_engine = ChromaRagEngine(kb_path=kb_path, persist_dir=chroma_dir)
        except Exception:
            # Keep startup alive if local Chroma metadata/db is corrupt or incompatible.
            rag_engine = TfidfRagEngine(kb_path)
    else:
        rag_engine = TfidfRagEngine(kb_path)
    return rag_engine
