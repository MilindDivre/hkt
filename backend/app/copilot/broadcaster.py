from __future__ import annotations

import asyncio
from collections import defaultdict

from fastapi import WebSocket


class SocketHub:
    def __init__(self) -> None:
        self._copilot: dict[str, set[WebSocket]] = defaultdict(set)
        self._signaling: dict[str, set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, channel: str, call_id: str, ws: WebSocket) -> None:
        async with self._lock:
            if channel == "copilot":
                self._copilot[call_id].add(ws)
            else:
                self._signaling[call_id].add(ws)

    async def disconnect(self, channel: str, call_id: str, ws: WebSocket) -> None:
        async with self._lock:
            target = self._copilot if channel == "copilot" else self._signaling
            if call_id in target and ws in target[call_id]:
                target[call_id].remove(ws)

    async def emit_copilot(self, call_id: str, event: dict) -> None:
        await self._emit(self._copilot, call_id, event)

    async def emit_signaling(self, call_id: str, event: dict) -> None:
        await self._emit(self._signaling, call_id, event)

    async def _emit(self, bucket: dict[str, set[WebSocket]], call_id: str, event: dict) -> None:
        clients = list(bucket.get(call_id, set()))
        dead: list[WebSocket] = []
        for ws in clients:
            try:
                await ws.send_json(event)
            except Exception:
                dead.append(ws)
        if dead:
            async with self._lock:
                for ws in dead:
                    bucket.get(call_id, set()).discard(ws)


hub = SocketHub()
