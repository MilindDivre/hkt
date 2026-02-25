from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import List

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")

logger = logging.getLogger(__name__)


class EmbeddingService:
    def __init__(self) -> None:
        self.provider = os.getenv("EMBEDDINGS_PROVIDER", "local").strip().lower()
        self.openai_api_key = os.getenv("OPENAI_API_KEY", "").strip()
        self.openai_model = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small").strip()
        self._local_model = None
        self._openai_client = None

    def _get_local_model(self):
        if self._local_model is None:
            from sentence_transformers import SentenceTransformer

            self._local_model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        return self._local_model

    def _get_openai_client(self):
        if self._openai_client is None:
            from openai import OpenAI

            self._openai_client = OpenAI(api_key=self.openai_api_key)
        return self._openai_client

    def _use_openai(self) -> bool:
        if self.provider != "openai":
            return False
        if not self.openai_api_key:
            logger.warning("EMBEDDINGS_PROVIDER=openai but OPENAI_API_KEY missing; falling back to local embeddings")
            return False
        return True

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        clean = [t if isinstance(t, str) else "" for t in texts]
        if not clean:
            return []

        if self._use_openai():
            client = self._get_openai_client()
            response = client.embeddings.create(model=self.openai_model, input=clean)
            return [item.embedding for item in response.data]

        model = self._get_local_model()
        vectors = model.encode(clean, normalize_embeddings=True)
        return [vec.tolist() for vec in vectors]

    def embed_one(self, text: str) -> List[float]:
        vectors = self.embed_texts([text])
        return vectors[0] if vectors else []


_service = EmbeddingService()


def active_provider_name() -> str:
    return "openai" if _service._use_openai() else "local"


def embed_texts(texts: List[str]) -> List[List[float]]:
    return _service.embed_texts(texts)


def embed_one(text: str) -> List[float]:
    return _service.embed_one(text)