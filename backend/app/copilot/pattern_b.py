from __future__ import annotations

import asyncio
import random
import time
from collections import deque
from typing import Any

from app.copilot import rag as rag_service
from app.copilot.broadcaster import hub
from app.settings import settings


def _now_ms() -> int:
    return int(time.time() * 1000)


def _contains_any(text: str, keywords: list[str]) -> bool:
    return any(k in text for k in keywords)


def _intent_from_text(text: str) -> str | None:
    if _contains_any(text, ["wire", "swift", "recall", "beneficiary", "cross-border"]):
        return "wire"
    if _contains_any(text, ["pep", "kyc", "source of funds", "due diligence"]):
        return "kyc"
    if _contains_any(text, ["trading", "order", "settlement", "t+1", "market hours"]):
        return "trading"
    if _contains_any(text, ["login", "mfa", "lockout", "authenticator", "account access"]):
        return "access"
    if _contains_any(text, ["card", "fraud", "chargeback", "dispute", "merchant descriptor"]):
        return "cards"
    return None


def _intent_from_evidence(evidence: list[dict[str, Any]]) -> str | None:
    if not evidence:
        return None
    top = evidence[0]
    source = str(top.get("source", "")).lower()
    top_text = f"{top.get('title', '')} {top.get('snippet', '')}".lower()
    if "kb:payments:" in source:
        return "wire"
    if "kb:kyc:" in source:
        return "kyc"
    if "kb:trading:" in source:
        return "trading"
    if "kb:access:" in source:
        return "access"
    if "kb:cards:" in source or "kb:fraud:" in source:
        return "cards"
    return _intent_from_text(top_text)


def _infer_intent(transcript: str, evidence: list[dict[str, Any]]) -> tuple[str, str, str, str]:
    transcript_intent = _intent_from_text(transcript.lower())
    evidence_intent = _intent_from_evidence(evidence)
    intent = transcript_intent or evidence_intent or "general"

    if intent == "wire":
        return (
            "wire",
            "open a wire recall request, validate cutoff eligibility, and track beneficiary bank response",
            "Can you confirm transfer amount, beneficiary country, and approximate send time?",
            "I can help with the wire recall. After quick verification, I will open a priority recall case and confirm cutoff eligibility.",
        )
    if intent == "kyc":
        return (
            "kyc",
            "start enhanced due diligence and capture source-of-funds documentation",
            "Is the customer already tagged as PEP, and do we have current ownership details?",
            "I can help with the PEP review. I will follow enhanced due diligence steps and confirm the required compliance checks.",
        )
    if intent == "cards":
        return (
            "cards",
            "place temporary card controls and start the dispute/chargeback workflow",
            "Do you recognize any part of the merchant descriptor, date, or amount?",
            "I can help with the card fraud dispute. I will secure the card first and initiate the claim workflow.",
        )
    if intent == "trading":
        return (
            "trading",
            "check pending order status with Markets Support and confirm settlement timeline",
            "Was this a market or limit order, and when was it submitted?",
            "I can help with the pending order. I will verify execution status and share the expected settlement timeline.",
        )
    if intent == "access":
        return (
            "access",
            "run secure account recovery and re-bind MFA after identity verification",
            "Do you still have access to your registered email or backup verification factor?",
            "I can help with the login and MFA issue. I will run secure recovery checks and restore access.",
        )

    return (
        "general",
        "open a support case and verify policy-aligned next steps",
        "Can you confirm when this issue started and what changed recently?",
        "I can help with this issue. I will review the policy steps and confirm the next action.",
    )


def _fallback_reply(transcript: str, evidence: list[dict[str, Any]]) -> dict[str, Any]:
    intent, action, next_question, opener = _infer_intent(transcript, evidence)
    top = evidence[0]["title"] if evidence else "knowledge base guidance"
    agent_say = f"{opener} Based on {top}, I will {action}."
    citations = [item.get("title", "KB Source") for item in evidence[:3]]
    alternative_suggestions = _build_alternative_suggestions(action=action, next_question=next_question, evidence=evidence)
    return {
        "intent": intent,
        "agent_say": agent_say,
        "next_question": next_question,
        "actions": [action],
        "compliance_note": "Verify identity first, minimize sensitive disclosure, and cite policy sources.",
        "citations": citations,
        "alternative_suggestions": alternative_suggestions,
    }


def _build_alternative_suggestions(action: str, next_question: str, evidence: list[dict[str, Any]]) -> list[str]:
    templates = [
        "I can support this now. After identity verification, I will {action}. {next_question}",
        "Thanks for reporting this. I will follow policy-backed steps to {action}, then confirm progress. {next_question}",
        "Understood. To protect your account, I will first verify identity and then {action}. {next_question}",
    ]
    suggestions: list[str] = []
    for idx, tpl in enumerate(templates):
        source_hint = ""
        if idx < len(evidence):
            source_hint = f" ({evidence[idx].get('title', 'KB Source')})"
        suggestions.append(tpl.format(action=action, next_question=next_question).strip() + source_hint)
    return suggestions


def _looks_generic_identity_only(text: str) -> bool:
    lowered = text.lower()
    generic_markers = [
        "confirm your identity",
        "full name",
        "date of birth",
        "verify your identity",
    ]
    domain_markers = [
        "wire",
        "pep",
        "kyc",
        "card",
        "fraud",
        "dispute",
        "trading",
        "settlement",
        "mfa",
        "login",
    ]
    return _contains_any(lowered, generic_markers) and not _contains_any(lowered, domain_markers)


async def _stream_reply_tokens(transcript: str, evidence: list[dict[str, Any]]):
    if settings.openai_api_key:
        try:
            from openai import AsyncOpenAI

            client = AsyncOpenAI(api_key=settings.openai_api_key)
            top_title = evidence[0].get("title", "KB Source") if evidence else "KB Source"
            prompt = (
                "You are a contact-center agent assistant. Keep response short, safe, and practical. "
                "Use the top evidence directly and keep the reply issue-specific. "
                "Do not return identity-only generic text.\n\n"
                f"Transcript:\n{transcript}\n\n"
                f"Top Evidence Title:\n{top_title}\n\n"
                f"Evidence:\n{evidence[:3]}\n"
            )
            stream = await client.chat.completions.create(
                model=settings.openai_model,
                stream=True,
                temperature=0.2,
                messages=[
                    {"role": "system", "content": "Return concise response text only."},
                    {"role": "user", "content": prompt},
                ],
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta.content if chunk.choices and chunk.choices[0].delta else None
                if delta:
                    yield delta
            return
        except Exception:
            pass

    payload = _fallback_reply(transcript, evidence)
    for token in payload["agent_say"].split(" "):
        await asyncio.sleep(random.uniform(0.05, 0.08))
        yield f"{token} "


class PatternBSession:
    def __init__(self, call_id: str) -> None:
        self.call_id = call_id
        self.final_utterances: deque[tuple[int, str]] = deque(maxlen=30)
        self.latest_partial = ""
        self.latest_evidence: list[dict[str, Any]] = []

        self._refresh_q: asyncio.Queue[bool] = asyncio.Queue()
        self._evidence_task = asyncio.create_task(self._evidence_loop(), name=f"rag-evidence-{call_id}")
        self._stream_task: asyncio.Task | None = None
        self._closed = False

    async def close(self) -> None:
        self._closed = True
        self._evidence_task.cancel()
        if self._stream_task:
            self._stream_task.cancel()
        await asyncio.gather(*(t for t in [self._evidence_task, self._stream_task] if t), return_exceptions=True)

    async def on_transcript(self, event_type: str, text: str, ts_ms: int) -> None:
        text = (text or "").strip()
        if not text:
            return
        if event_type == "transcript.partial":
            self.latest_partial = text
            await self._refresh_q.put(True)
            return

        self.final_utterances.append((ts_ms, text))
        self.latest_partial = ""
        await self._refresh_q.put(True)
        await self._start_stable_lane()

    def _query_text(self) -> str:
        finals = [t for _, t in list(self.final_utterances)[-3:]]
        parts = finals + ([self.latest_partial] if self.latest_partial else [])
        return "\n".join(p for p in parts if p.strip()).strip()

    def _transcript_window(self) -> str:
        cutoff = _now_ms() - 25_000
        lines = [text for ts, text in self.final_utterances if ts >= cutoff]
        if self.latest_partial:
            lines.append(self.latest_partial)
        return "\n".join(lines).strip()

    async def _evidence_loop(self) -> None:
        while not self._closed:
            await self._refresh_q.get()
            await asyncio.sleep(0.85)
            while not self._refresh_q.empty():
                self._refresh_q.get_nowait()

            query = self._query_text()
            if not query:
                continue

            start = time.perf_counter()
            sources = rag_service.rag_engine.search(query, 5) if rag_service.rag_engine else []
            latency_ms = int((time.perf_counter() - start) * 1000)
            self.latest_evidence = sources

            await hub.emit_copilot(
                self.call_id,
                {
                    "type": "retrieval.update",
                    "call_id": self.call_id,
                    "query": query,
                    "items": sources,
                    "latency_ms": latency_ms,
                    "ts_ms": _now_ms(),
                },
            )

    async def _start_stable_lane(self) -> None:
        if self._stream_task and not self._stream_task.done():
            self._stream_task.cancel()
            await asyncio.gather(self._stream_task, return_exceptions=True)
        self._stream_task = asyncio.create_task(self._stable_lane(), name=f"rag-stable-{self.call_id}")

    async def _stable_lane(self) -> None:
        transcript = self._transcript_window()
        evidence = self.latest_evidence[:3]

        full_text = ""
        try:
            async for token in _stream_reply_tokens(transcript, evidence):
                full_text += token
                await hub.emit_copilot(
                    self.call_id,
                    {
                        "type": "assistant.tokens",
                        "call_id": self.call_id,
                        "text": token,
                        "ts_ms": _now_ms(),
                    },
                )

            fallback = _fallback_reply(transcript, evidence)
            final_agent_say = full_text.strip()
            if not final_agent_say or _looks_generic_identity_only(final_agent_say):
                final_agent_say = fallback["agent_say"]
            payload = {
                "agent_say": final_agent_say,
                "next_question": fallback["next_question"],
                "actions": fallback["actions"],
                "compliance_note": fallback["compliance_note"],
                "citations": fallback["citations"],
                "alternative_suggestions": fallback["alternative_suggestions"],
            }
            await hub.emit_copilot(
                self.call_id,
                {
                    "type": "assistant.checkpoint",
                    "call_id": self.call_id,
                    "payload": payload,
                    "ts_ms": _now_ms(),
                },
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            await hub.emit_copilot(
                self.call_id,
                {
                    "type": "error",
                    "call_id": self.call_id,
                    "message": f"Stable lane failed: {exc}",
                    "ts_ms": _now_ms(),
                },
            )


class PatternBManager:
    def __init__(self) -> None:
        self._sessions: dict[str, PatternBSession] = {}
        self._lock = asyncio.Lock()

    async def on_transcript_event(
        self,
        call_id: str,
        event_type: str,
        text: str,
        ts_ms: int,
        speaker: str | None = None,
    ) -> None:
        if event_type not in {"transcript.partial", "transcript.final"}:
            return
        role = (speaker or "customer").lower()
        if role not in {"customer", "user"}:
            return
        async with self._lock:
            session = self._sessions.get(call_id)
            if session is None:
                session = PatternBSession(call_id)
                self._sessions[call_id] = session
        await session.on_transcript(event_type, text, ts_ms)

    async def close_call(self, call_id: str) -> None:
        async with self._lock:
            session = self._sessions.pop(call_id, None)
        if session:
            await session.close()


pattern_b_manager = PatternBManager()
