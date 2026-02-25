from __future__ import annotations

import os
from pathlib import Path

import chromadb
from chromadb.api.models.Collection import Collection
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")

_CHROMA_PATH = os.getenv("CHROMA_PATH", "./chroma_store")
_COLLECTION_NAME = os.getenv("CHROMA_COLLECTION", "ib_kb")
_CLIENT = None
_COLLECTION = None


def _resolve_chroma_path() -> str:
    p = Path(_CHROMA_PATH)
    if not p.is_absolute():
        p = ROOT_DIR / p
    p.mkdir(parents=True, exist_ok=True)
    return str(p)


def get_collection() -> Collection:
    global _CLIENT, _COLLECTION
    if _CLIENT is None:
        _CLIENT = chromadb.PersistentClient(path=_resolve_chroma_path())
    if _COLLECTION is None:
        _COLLECTION = _CLIENT.get_or_create_collection(name=_COLLECTION_NAME)
    return _COLLECTION


def get_collection_count() -> int:
    try:
        return get_collection().count()
    except Exception:
        return 0