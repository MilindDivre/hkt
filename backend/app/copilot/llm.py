from __future__ import annotations

import json
from typing import Any

from app.copilot.store import CallSession


def _safe_json_load(text: str) -> dict[str, Any] | None:
    try:
        return json.loads(text)
    except Exception:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        return json.loads(text[start : end + 1])
    except Exception:
        return None


class LLMService:
    def __init__(self, provider: str, model: str, api_key: str | None = None):
        self.provider = provider.strip().lower()
        self.model = model
        self.api_key = api_key
        self._client = None
        if self.provider == "openai" and self.api_key:
            try:
                from openai import AsyncOpenAI

                self._client = AsyncOpenAI(api_key=self.api_key)
            except Exception:
                self._client = None

    @property
    def enabled(self) -> bool:
        return self.provider == "openai" and self._client is not None

    async def suggest_reply(
        self,
        messages: list[dict[str, str]],
        sources: list[dict[str, Any]],
        call_context: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        if not self.enabled:
            return None

        prompt = {
            "messages": messages[-8:],
            "sources": sources[:3],
            "call_context": call_context or {},
            "task": "Generate one concise customer-support reply using sources.",
            "output_json_schema": {"reply": "string", "confidence": "low|medium|high"},
        }

        response = await self._client.responses.create(
            model=self.model,
            input=[
                {
                    "role": "system",
                    "content": "You are a contact-center copilot. Return strict JSON only.",
                },
                {"role": "user", "content": json.dumps(prompt)},
            ],
            temperature=0.2,
        )
        text = getattr(response, "output_text", "") or ""
        data = _safe_json_load(text)
        if not data:
            return None
        reply = str(data.get("reply", "")).strip()
        confidence = str(data.get("confidence", "medium")).lower()
        if confidence not in {"low", "medium", "high"}:
            confidence = "medium"
        if not reply:
            return None
        return {"reply": reply, "confidence": confidence}

    async def acw_report(
        self,
        session: CallSession,
        baseline_report: dict[str, Any],
    ) -> dict[str, Any]:
        if not self.enabled:
            return baseline_report

        transcript = [t for t in session.transcript if t.get("type") == "transcript.final"][-8:]
        prompt = {
            "call_id": session.call_id,
            "transcript_final_lines": transcript,
            "voice_metrics": baseline_report.get("voice_metrics", {}),
            "baseline": baseline_report,
            "task": "Improve clarity and coaching value of ACW report. Keep same shape.",
            "output_json_schema": {
                "summary": "string",
                "action_items": ["string"],
                "tags": ["string"],
                "disposition": "string",
                "category": "string",
                "subcategory": "string",
                "escalation_flag": "boolean",
                "sentiment_outcome": "string",
                "qa": {
                    "overall": "int",
                    "sections": [{"name": "string", "score": "int"}],
                    "strengths": ["string"],
                    "improvements": ["string"],
                },
                "coaching": {"better_phrases": ["string"], "missed_actions": ["string"]},
            },
        }
        response = await self._client.responses.create(
            model=self.model,
            input=[
                {
                    "role": "system",
                    "content": "You are a QA coach for contact centers. Return strict JSON only.",
                },
                {"role": "user", "content": json.dumps(prompt)},
            ],
            temperature=0.2,
        )
        text = getattr(response, "output_text", "") or ""
        data = _safe_json_load(text)
        if not data:
            return baseline_report

        merged = dict(baseline_report)
        for key in [
            "summary",
            "action_items",
            "tags",
            "disposition",
            "category",
            "subcategory",
            "escalation_flag",
            "sentiment_outcome",
            "qa",
            "coaching",
        ]:
            if key in data:
                merged[key] = data[key]
        return merged
