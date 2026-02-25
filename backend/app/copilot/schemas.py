from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class WsEnvelope(BaseModel):
    type: str
    call_id: str


class TranscriptEvent(BaseModel):
    type: Literal["transcript.partial", "transcript.final"]
    call_id: str
    text: str
    ts_ms: int
    speaker: str | None = None


class VoiceMetricsEvent(BaseModel):
    type: Literal["metrics.voice"] = "metrics.voice"
    call_id: str
    silence_ms_last_30s: int
    longest_silence_ms: int
    talk_ratio_agent: float
    talk_ratio_customer: float
    interruptions_count: int
    sentiment_score: float
    sentiment_label: str
    risk_level: Literal["low", "medium", "high"]
    ts_ms: int


class RagSearchRequest(BaseModel):
    query: str
    top_k: int = Field(default=3, ge=1, le=10)


class RagSource(BaseModel):
    title: str
    score: float
    snippet: str
    confidence: Literal["low", "medium", "high"]


class RagSearchResponse(BaseModel):
    results: list[RagSource]


class TTSRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    voice: str | None = None
    speed: float | None = Field(default=None, ge=0.25, le=4.0)


class ChatMessage(BaseModel):
    role: Literal["customer", "agent", "system"]
    text: str


class SuggestRequest(BaseModel):
    channel: Literal["voice", "chat"] = "chat"
    messages: list[ChatMessage]
    call_context: dict = Field(default_factory=dict)


class SuggestResponse(BaseModel):
    reply: str
    confidence: Literal["low", "medium", "high"]
    sources: list[RagSource]


class SuggestionEvent(BaseModel):
    type: Literal["copilot.suggestion"] = "copilot.suggestion"
    call_id: str
    reply: str
    confidence: Literal["low", "medium", "high"]
    sources: list[RagSource]
    ts_ms: int


class QASection(BaseModel):
    name: str
    score: int


class QAReport(BaseModel):
    overall: int
    sections: list[QASection]
    strengths: list[str]
    improvements: list[str]


class CoachingReport(BaseModel):
    better_phrases: list[str]
    missed_actions: list[str]


class ACWReport(BaseModel):
    type: Literal["acw.report"] = "acw.report"
    call_id: str
    summary: str
    action_items: list[str]
    tags: list[str]
    disposition: str
    category: str
    subcategory: str
    escalation_flag: bool
    sentiment_outcome: str
    qa: QAReport
    coaching: CoachingReport
    voice_metrics: dict
    ts_ms: int


class EndCallRequest(BaseModel):
    call_id: str


class EndCallResponse(BaseModel):
    report: ACWReport


class HealthResponse(BaseModel):
    ok: bool = True


class CallRecord(BaseModel):
    call_id: str
    qa_overall: int
    sentiment_outcome: str
    risk_level: str
    disposition: str
    ts_ms: int


class SupervisorListResponse(BaseModel):
    calls: list[CallRecord]


class WebRTCIceCandidatePayload(BaseModel):
    candidate: str
    sdpMid: str | None = None
    sdpMLineIndex: int | None = None
