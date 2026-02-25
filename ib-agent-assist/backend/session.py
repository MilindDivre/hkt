from __future__ import annotations

import asyncio
import logging
import time
from collections import deque
from typing import Any, Awaitable, Callable

from .llm import build_checkpoint, stream_assistant_tokens, summarize_short
from .prompts import build_prompt
from .retrieval import retrieve_evidence

logger = logging.getLogger(__name__)

SendFn = Callable[[dict[str, Any]], Awaitable[None]]


class Session:
    def __init__(self, send_fn: SendFn) -> None:
        self.send = send_fn
        self.filters: dict[str, Any] = {}
        self.final_utterances: deque[tuple[int, str]] = deque(maxlen=20)
        self.latest_partial: str = ""
        self.latest_evidence: list[dict[str, Any]] = []
        self.last_retrieval_ts: int = 0
        self.running_summary: str = ""

        self._evidence_signal: asyncio.Queue[bool] = asyncio.Queue()
        self._evidence_task = asyncio.create_task(self._evidence_loop())
        self._summary_task = asyncio.create_task(self._summary_loop())
        self._stream_task: asyncio.Task | None = None
        self._closed = False

    async def close(self) -> None:
        self._closed = True
        for task in [self._evidence_task, self._summary_task, self._stream_task]:
            if task:
                task.cancel()
        await asyncio.gather(*(t for t in [self._evidence_task, self._summary_task, self._stream_task] if t), return_exceptions=True)

    async def on_session_start(self, payload: dict[str, Any]) -> None:
        await self.send(
            {
                "type": "session.ready",
                "session_id": payload.get("session_id", "demo-session"),
                "agent_id": payload.get("agent_id", "A1"),
                "ts_ms": _now_ms(),
            }
        )

    async def on_filters_set(self, payload: dict[str, Any]) -> None:
        filters = payload.get("filters") or {}
        allowed = {"region", "product", "doc_type", "risk_level"}
        self.filters = {k: v for k, v in filters.items() if k in allowed and v}
        await self._signal_evidence_refresh()

    async def on_transcript_partial(self, payload: dict[str, Any]) -> None:
        self.latest_partial = (payload.get("text") or "").strip()
        await self._signal_evidence_refresh()

    async def on_transcript_final(self, payload: dict[str, Any]) -> None:
        text = (payload.get("text") or "").strip()
        if not text:
            return
        raw_ts = int(payload.get("ts_ms") or 0)
        ts_ms = raw_ts if raw_ts > 1_000_000_000_000 else _now_ms()
        self.final_utterances.append((ts_ms, text))
        self.latest_partial = ""
        await self._signal_evidence_refresh()
        await self._start_suggestion_stream()

    async def _signal_evidence_refresh(self) -> None:
        try:
            self._evidence_signal.put_nowait(True)
        except asyncio.QueueFull:
            pass

    def _transcript_window(self) -> list[str]:
        cutoff = _now_ms() - 25_000
        rows = [text for ts, text in self.final_utterances if ts >= cutoff]
        if self.latest_partial:
            rows.append(self.latest_partial)
        return rows

    def _build_retrieval_query(self) -> str:
        finals = [t for _, t in list(self.final_utterances)[-3:]]
        parts = finals + ([self.latest_partial] if self.latest_partial else [])
        return "\n".join([p for p in parts if p.strip()]).strip()

    async def _evidence_loop(self) -> None:
        while not self._closed:
            await self._evidence_signal.get()
            await asyncio.sleep(0.85)
            while not self._evidence_signal.empty():
                self._evidence_signal.get_nowait()

            query = self._build_retrieval_query()
            if not query:
                continue

            t0 = time.perf_counter()
            items = await asyncio.to_thread(retrieve_evidence, query, 5, self.filters or None)
            latency_ms = int((time.perf_counter() - t0) * 1000)
            self.latest_evidence = items
            self.last_retrieval_ts = _now_ms()
            logger.info("retrieval latency=%sms items=%s", latency_ms, len(items))

            await self.send(
                {
                    "type": "retrieval.update",
                    "query": query,
                    "items": items,
                    "ts_ms": _now_ms(),
                }
            )

    async def _start_suggestion_stream(self) -> None:
        if self._stream_task and not self._stream_task.done():
            self._stream_task.cancel()
            await asyncio.gather(self._stream_task, return_exceptions=True)
        self._stream_task = asyncio.create_task(self._suggestion_loop())

    async def _suggestion_loop(self) -> None:
        transcript = "\n".join(self._transcript_window())
        evidence = self.latest_evidence[:3]
        prompt = build_prompt(transcript, evidence)

        full_text = ""
        try:
            async for token in stream_assistant_tokens(prompt, transcript, evidence):
                full_text += token
                await self.send({"type": "assistant.tokens", "text": token, "ts_ms": _now_ms()})

            checkpoint = build_checkpoint(full_text, transcript, evidence)
            await self.send({"type": "assistant.checkpoint", "payload": checkpoint, "ts_ms": _now_ms()})
        except asyncio.CancelledError:
            logger.info("suggestion stream cancelled")
            raise
        except Exception as exc:
            await self.send({"type": "error", "message": f"Suggestion stream failed: {exc}", "ts_ms": _now_ms()})

    async def _summary_loop(self) -> None:
        while not self._closed:
            await asyncio.sleep(30)
            transcript = "\n".join(self._transcript_window())
            if transcript:
                self.running_summary = await summarize_short(transcript)


def _now_ms() -> int:
    return int(time.time() * 1000)
