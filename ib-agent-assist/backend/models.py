from __future__ import annotations

from pydantic import BaseModel, Field


class SessionStart(BaseModel):
    type: str = "session.start"
    session_id: str
    agent_id: str = "A1"


class TranscriptMessage(BaseModel):
    type: str
    text: str
    ts_ms: int = Field(default=0)


class FiltersSet(BaseModel):
    type: str = "filters.set"
    filters: dict


class AssistantCheckpoint(BaseModel):
    agent_say: str
    next_question: str
    actions: list[str]
    compliance_note: str
    citations: list[str]