from __future__ import annotations

import gc
import os
import shutil
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))
load_dotenv(ROOT_DIR / ".env")

import chromadb


def main() -> None:
    chroma_path = os.getenv("CHROMA_PATH", "./chroma_store")
    collection_name = os.getenv("CHROMA_COLLECTION", "ib_kb")

    path = Path(chroma_path)
    if not path.is_absolute():
        path = ROOT_DIR / path

    client = chromadb.PersistentClient(path=str(path))
    try:
        client.delete_collection(collection_name)
        print(f"Deleted collection: {collection_name}")
    except Exception:
        print(f"Collection not found or already deleted: {collection_name}")

    # Best effort: release this process handle before deleting sqlite files on Windows.
    del client
    gc.collect()

    if path.exists():
        removed = False
        last_error = None
        for _ in range(6):
            try:
                shutil.rmtree(path)
                removed = True
                break
            except PermissionError as exc:
                last_error = exc
                time.sleep(0.4)
        if removed:
            print(f"Removed chroma path: {path}")
        else:
            print("Could not remove chroma path because files are in use by another process.")
            print(f"Path: {path}")
            print("Stop the running backend/ingest process and re-run this script.")
            if last_error:
                print(f"Last error: {last_error}")
    path.mkdir(parents=True, exist_ok=True)
    print("Chroma reset complete")


if __name__ == "__main__":
    main()
