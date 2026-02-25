from __future__ import annotations

import asyncio
import json
import os
import random
import re
from pathlib import Path
from typing import Any, AsyncIterator

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()


def _intent_hints(text: str) -> dict[str, Any]:
    t = text.lower()
    if "wire" in t or "swift" in t:
        return {
            "action": "Open a wire-recall case and verify cutoff eligibility",
            "question": "Can you confirm transfer date, amount, and beneficiary country?",
        }
    if "pep" in t or "kyc" in t:
        return {
            "action": "Start enhanced due diligence workflow",
            "question": "Please confirm source of funds and expected transaction profile.",
        }
    if "fraud" in t or "dispute" in t or "card" in t:
        return {
            "action": "Place temporary card controls and open a dispute case",
            "question": "Do you recognize any part of the merchant descriptor or date?",
        }
    if "trading" in t or "order" in t or "settlement" in t:
        return {
            "action": "Check order state with Markets Support and share settlement guidance",
            "question": "Was this a market or limit order, and which exchange session?",
        }
    if "mfa" in t or "login" in t or "lock" in t:
        return {
            "action": "Run secure MFA reset and account unlock checks",
            "question": "Do you still have access to your registered email or backup method?",
        }
    return {
        "action": "Create a support case and confirm policy-aligned next steps",
        "question": "Could you confirm the main issue and when it started?",
    }


def _fallback_agent_say(transcript: str, evidence_items: list[dict[str, Any]]) -> str:
    hints = _intent_hints(transcript)
    top_source = evidence_items[0]["source"] if evidence_items else "kb:general:001"
    return (
        "I can help with that. Before proceeding, please complete identity verification. "
        f"Based on current policy ({top_source}), I will {hints['action'].lower()}. "
        "I will avoid sharing sensitive details until verification is complete."
    )


def _tokenize_for_stream(text: str) -> list[str]:
    return [part + " " for part in text.split()]


def _extract_json(text: str) -> dict[str, Any] | None:
    match = re.search(r"\{[\s\S]*\}", text)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


def _normalize_checkpoint(raw: dict[str, Any] | None, generated_text: str, transcript: str, evidence_items: list[dict[str, Any]]) -> dict[str, Any]:
    hints = _intent_hints(transcript)
    citations = [item.get("source") for item in evidence_items[:3] if item.get("source")]

    checkpoint = raw or {}
    agent_say = (checkpoint.get("agent_say") or generated_text or _fallback_agent_say(transcript, evidence_items)).strip()
    if len(agent_say.split()) > 80:
        agent_say = " ".join(agent_say.split()[:80])

    return {
        "agent_say": agent_say,
        "next_question": checkpoint.get("next_question") or hints["question"],
        "actions": checkpoint.get("actions") or [hints["action"]],
        "compliance_note": checkpoint.get("compliance_note")
        or "Verify identity, minimize sensitive disclosure, and log citations.",
        "citations": checkpoint.get("citations") or citations,
    }


async def stream_assistant_tokens(prompt: str, transcript: str, evidence_items: list[dict[str, Any]]) -> AsyncIterator[str]:
    if OPENAI_API_KEY:
        try:
            from openai import AsyncOpenAI

            client = AsyncOpenAI(api_key=OPENAI_API_KEY)
            stream = await client.chat.completions.create(
                model=OPENAI_MODEL,
                temperature=0.2,
                stream=True,
                messages=[
                    {"role": "system", "content": "Return concise JSON plus readable response tokens."},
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

    text = _fallback_agent_say(transcript, evidence_items)
    for token in _tokenize_for_stream(text):
        await asyncio.sleep(random.uniform(0.05, 0.08))
        yield token


def build_checkpoint(full_text: str, transcript: str, evidence_items: list[dict[str, Any]]) -> dict[str, Any]:
    parsed = _extract_json(full_text)
    return _normalize_checkpoint(parsed, full_text.strip(), transcript, evidence_items)


async def summarize_short(transcript: str) -> str:
    text = transcript.strip()
    if not text:
        return ""

    if OPENAI_API_KEY:
        try:
            from openai import AsyncOpenAI

            client = AsyncOpenAI(api_key=OPENAI_API_KEY)
            resp = await client.chat.completions.create(
                model=OPENAI_MODEL,
                temperature=0.1,
                messages=[
                    {"role": "system", "content": "Summarize in 1-2 lines for agent context."},
                    {"role": "user", "content": text[-1200:]},
                ],
            )
            return (resp.choices[0].message.content or "").strip()
        except Exception:
            pass

    hints = _intent_hints(text)
    return f"Issue in progress: {hints['action']}. Waiting for: {hints['question']}"