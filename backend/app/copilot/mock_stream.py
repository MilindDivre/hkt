from __future__ import annotations

import itertools
import random
import time

PHRASES = [
    "I am seeing an extra charge on my latest bill and need help",
    "My internet has been unstable since yesterday evening",
    "Can you confirm whether my plan includes international coverage",
    "I already restarted the router but the issue keeps coming back",
    "I would like to avoid cancellation if this can be fixed quickly",
    "Thank you for checking that, I appreciate the fast support",
]


class MockTranscriptGenerator:
    def __init__(self) -> None:
        self._phrase_cycle = itertools.cycle(PHRASES)
        self.active_words: list[str] = []
        self.revealed = 0
        self.last_emit_ts = 0.0

    def step(self, speaking: bool) -> tuple[str, str] | None:
        now = time.monotonic()
        if speaking:
            if not self.active_words:
                self.active_words = next(self._phrase_cycle).split()
                self.revealed = 0

            if now - self.last_emit_ts >= 0.9 and self.revealed < len(self.active_words):
                jump = random.choice([2, 3])
                self.revealed = min(len(self.active_words), self.revealed + jump)
                self.last_emit_ts = now
                text = " ".join(self.active_words[: self.revealed])
                return ("transcript.partial", text)

        if not speaking and self.active_words:
            final_text = " ".join(self.active_words)
            self.active_words = []
            self.revealed = 0
            self.last_emit_ts = now
            return ("transcript.final", final_text)

        if not speaking and now - self.last_emit_ts >= 1.2:
            self.last_emit_ts = now
            return ("transcript.partial", "[listening for customer response]")

        return None
