from __future__ import annotations

import time

from app.copilot.store import CallSession


def _qa_section(name: str, base: int, swing: int = 8) -> dict:
    return {"name": name, "score": max(55, min(98, base + swing))}


def build_acw_report(session: CallSession) -> dict:
    final_lines = [t["text"] for t in session.transcript if t.get("type") == "transcript.final"]
    metrics = session.metrics.snapshot()
    metrics["risk_level"] = session.risk_level
    sentiment_outcome = "negative" if session.sentiment_score < -0.2 else "neutral" if session.sentiment_score < 0.2 else "positive"

    summary = (
        "Customer contacted support regarding account and billing concerns. "
        "Agent confirmed intent, reviewed policy guidance, and proposed resolution steps. "
        "Call ended with clear follow-up actions and documented next steps."
    )
    if final_lines:
        summary = f"Issue discussed: {final_lines[-1][:140]}. Agent guided customer through troubleshooting and policy clarification."

    base = 84
    if metrics["interruptions_count"] > 4:
        base -= 8
    if metrics["silence_ms_last_30s"] > 12000:
        base -= 5
    if sentiment_outcome == "negative":
        base -= 7

    qa_sections = [
        _qa_section("greeting_verification", base - 1),
        _qa_section("empathy_tone", base - 3),
        _qa_section("diagnosis", base - 2),
        _qa_section("accuracy", base),
        _qa_section("resolution_clarity", base - 2),
        _qa_section("compliance", base + 1),
        _qa_section("closing", base - 1),
    ]
    overall = int(sum(s["score"] for s in qa_sections) / len(qa_sections))

    return {
        "type": "acw.report",
        "call_id": session.call_id,
        "summary": summary,
        "action_items": [
            "Send confirmation email with troubleshooting steps.",
            "Set reminder to verify fix within 24 hours.",
            "Log case note in CRM and attach call summary.",
        ],
        "tags": ["billing", "retention", "follow_up"],
        "disposition": "resolved" if sentiment_outcome != "negative" else "escalation_recommended",
        "category": "Account Support",
        "subcategory": "Billing Clarification",
        "escalation_flag": sentiment_outcome == "negative" or metrics["interruptions_count"] >= 5,
        "sentiment_outcome": sentiment_outcome,
        "qa": {
            "overall": overall,
            "sections": qa_sections,
            "strengths": [
                "Maintained structured troubleshooting flow.",
                "Provided clear policy explanation with next steps.",
            ],
            "improvements": [
                "Reduce dead air while searching internal notes.",
                "Use more proactive empathy statements early in the call.",
            ],
        },
        "coaching": {
            "better_phrases": [
                "I can see why that is frustrating; let me fix this with you now.",
                "Here is exactly what I will do in the next two minutes.",
                "Before we close, let me confirm the resolution in one line.",
            ],
            "missed_actions": [
                "Offer callback preference when silence exceeds 10 seconds.",
                "Confirm customer acceptance before moving to close.",
            ],
        },
        "voice_metrics": metrics,
        "ts_ms": int(time.time() * 1000),
    }
