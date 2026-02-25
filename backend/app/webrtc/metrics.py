from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field


@dataclass
class VoiceMetricsTracker:
    intervals: deque[tuple[float, float, bool]] = field(default_factory=deque)
    last_ts: float | None = None
    state_speaking: bool = False
    silence_run_start: float | None = None
    longest_silence_ms: int = 0
    interruptions_count: int = 0
    customer_speech_ms: float = 0.0
    agent_proxy_ms: float = 0.0
    last_speech_end_ts: float | None = None

    def update(self, speaking: bool, ts: float | None = None) -> None:
        now = ts or time.monotonic()
        if self.last_ts is None:
            self.last_ts = now
            if not speaking:
                self.silence_run_start = now
            self.state_speaking = speaking
            return

        delta_ms = max(0.0, (now - self.last_ts) * 1000.0)
        self.intervals.append((self.last_ts, now, self.state_speaking))

        if self.state_speaking:
            self.customer_speech_ms += delta_ms

        if speaking != self.state_speaking:
            if speaking:
                if self.silence_run_start is not None:
                    silence_ms = int((now - self.silence_run_start) * 1000)
                    self.longest_silence_ms = max(self.longest_silence_ms, silence_ms)
                    if self.last_speech_end_ts is not None and silence_ms < 350:
                        self.interruptions_count += 1
                self.silence_run_start = None
            else:
                self.last_speech_end_ts = now
                self.silence_run_start = now

        self.state_speaking = speaking
        self.last_ts = now
        self._trim_old(now)

    def register_agent_text(self, text: str) -> None:
        # Simple heuristic: reading/speaking speed proxy from text length.
        words = max(1, len(text.split()))
        self.agent_proxy_ms += words * 220

    def register_agent_audio_ms(self, duration_ms: float) -> None:
        self.agent_proxy_ms += max(0.0, duration_ms)

    def silence_ms_last_30s(self, now: float | None = None) -> int:
        now = now or time.monotonic()
        lookback = now - 30.0
        total = 0.0
        for start, end, speaking in self.intervals:
            if end < lookback:
                continue
            overlap_start = max(start, lookback)
            overlap_end = min(end, now)
            if overlap_end <= overlap_start:
                continue
            if not speaking:
                total += (overlap_end - overlap_start) * 1000.0
        if not self.state_speaking and self.last_ts is not None:
            total += max(0.0, (now - self.last_ts) * 1000.0)
        return int(total)

    def snapshot(self) -> dict:
        now = time.monotonic()
        silence = self.silence_ms_last_30s(now)
        customer = max(1.0, self.customer_speech_ms)
        agent = max(self.agent_proxy_ms, customer * 0.55)
        total = customer + agent
        customer_ratio = customer / total
        agent_ratio = agent / total
        return {
            "silence_ms_last_30s": silence,
            "longest_silence_ms": self.longest_silence_ms,
            "talk_ratio_agent": round(agent_ratio, 3),
            "talk_ratio_customer": round(customer_ratio, 3),
            "interruptions_count": self.interruptions_count,
        }

    def _trim_old(self, now: float) -> None:
        threshold = now - 45.0
        while self.intervals and self.intervals[0][1] < threshold:
            self.intervals.popleft()
