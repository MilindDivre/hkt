from __future__ import annotations

from typing import Any


def build_prompt(transcript: str, evidence_items: list[dict[str, Any]]) -> str:
    evidence_lines = []
    for item in evidence_items[:3]:
        evidence_lines.append(
            f"- [{item.get('source','kb:unknown')}] {item.get('title','Untitled')}: {item.get('snippet','')}"
        )

    evidence_block = "\n".join(evidence_lines) if evidence_lines else "- No evidence returned"

    return (
        "You are an investment-bank contact-center agent assistant. All content is fictional.\n"
        "Produce concise, safe guidance in bank contact-center style.\n"
        "Requirements:\n"
        "1) Keep agent_say under 80 words.\n"
        "2) Confirm identity before sensitive actions.\n"
        "3) Do not reveal sensitive account details.\n"
        "4) Include citations as source IDs like kb:...\n"
        "Return JSON keys: agent_say, next_question, actions (array), compliance_note, citations (array).\n\n"
        f"Transcript:\n{transcript}\n\n"
        f"Evidence:\n{evidence_block}\n"
    )