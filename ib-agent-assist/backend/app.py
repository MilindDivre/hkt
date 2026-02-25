from __future__ import annotations

import json
import logging
import time

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from .chroma_store import get_collection_count
from .session import Session

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="IB Contact Center Streaming RAG (Pattern B)")


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "collection_count": get_collection_count()}


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    send_lock = None

    async def send_json(payload: dict) -> None:
        nonlocal send_lock
        if send_lock is None:
            import asyncio

            send_lock = asyncio.Lock()
        async with send_lock:
            await ws.send_json(payload)

    session = Session(send_json)
    try:
        count = get_collection_count()
        if count == 0:
            await send_json(
                {
                    "type": "error",
                    "message": "Knowledge base is empty. Run scripts/generate_fake_docs.py and scripts/ingest_to_chroma.py.",
                    "ts_ms": _now_ms(),
                }
            )

        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await send_json({"type": "error", "message": "Invalid JSON payload", "ts_ms": _now_ms()})
                continue

            msg_type = msg.get("type")
            if msg_type == "session.start":
                await session.on_session_start(msg)
            elif msg_type == "filters.set":
                await session.on_filters_set(msg)
            elif msg_type == "transcript.partial":
                await session.on_transcript_partial(msg)
            elif msg_type == "transcript.final":
                await session.on_transcript_final(msg)
            else:
                await send_json({"type": "error", "message": f"Unknown message type: {msg_type}", "ts_ms": _now_ms()})
    except WebSocketDisconnect:
        logger.info("websocket disconnected")
    except Exception as exc:
        logger.exception("websocket session failed")
        await ws.send_json({"type": "error", "message": str(exc), "ts_ms": _now_ms()})
    finally:
        await session.close()


def _now_ms() -> int:
    return int(time.time() * 1000)