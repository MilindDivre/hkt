from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any

from aiortc import RTCPeerConnection

from app.webrtc.metrics import VoiceMetricsTracker


@dataclass
class CallSession:
    call_id: str
    mock_mode: bool
    metrics: VoiceMetricsTracker = field(default_factory=VoiceMetricsTracker)
    transcript: list[dict[str, Any]] = field(default_factory=list)
    chat_messages: list[dict[str, str]] = field(default_factory=list)
    sentiment_score: float = 0.1
    risk_level: str = "low"
    started_ts_ms: int = field(default_factory=lambda: int(time.time() * 1000))
    last_transcript_ts_ms: int = 0
    pc: RTCPeerConnection | None = None
    audio_task: asyncio.Task | None = None
    audio_tasks: dict[str, asyncio.Task] = field(default_factory=dict)
    track_roles: dict[str, str] = field(default_factory=dict)
    strict_transcript: bool = False
    metrics_task: asyncio.Task | None = None
    mock_task: asyncio.Task | None = None

    def update_sentiment(self, text: str) -> None:
        lowered = text.lower()
        if any(word in lowered for word in ["angry", "cancel", "refund", "bad", "frustrated", "complaint"]):
            self.sentiment_score -= 0.14
        if any(word in lowered for word in ["thanks", "great", "resolved", "perfect", "appreciate"]):
            self.sentiment_score += 0.12
        self.sentiment_score = max(-1.0, min(1.0, self.sentiment_score))
        if self.sentiment_score < -0.35:
            self.risk_level = "high"
        elif self.sentiment_score < 0.05:
            self.risk_level = "medium"
        else:
            self.risk_level = "low"


class InMemoryStore:
    def __init__(self) -> None:
        self.sessions: dict[str, CallSession] = {}
        self.reports: dict[str, dict[str, Any]] = {}
        self.call_records: list[dict[str, Any]] = []
        self._lock = asyncio.Lock()

    async def get_or_create_session(self, call_id: str, mock_mode: bool) -> CallSession:
        async with self._lock:
            session = self.sessions.get(call_id)
            if session is None:
                session = CallSession(call_id=call_id, mock_mode=mock_mode)
                self.sessions[call_id] = session
            return session

    async def get_session(self, call_id: str) -> CallSession | None:
        async with self._lock:
            return self.sessions.get(call_id)

    async def save_report(self, call_id: str, report: dict[str, Any]) -> None:
        async with self._lock:
            self.reports[call_id] = report
            self.call_records.insert(
                0,
                {
                    "call_id": call_id,
                    "qa_overall": report["qa"]["overall"],
                    "sentiment_outcome": report["sentiment_outcome"],
                    "risk_level": report["voice_metrics"].get("risk_level", "low"),
                    "disposition": report["disposition"],
                    "ts_ms": report["ts_ms"],
                },
            )
            self.call_records = self.call_records[:40]

    async def get_report(self, call_id: str) -> dict[str, Any] | None:
        async with self._lock:
            return self.reports.get(call_id)

    async def list_calls(self) -> list[dict[str, Any]]:
        async with self._lock:
            return list(self.call_records)


store = InMemoryStore()
