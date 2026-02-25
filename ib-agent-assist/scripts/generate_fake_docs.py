from __future__ import annotations

import json
import random
from datetime import date, timedelta
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT_DIR / "fake_docs" / "docs"

random.seed(42)

DOC_TYPES = ["policy", "playbook", "faq", "script"]
PRODUCTS = ["wealth", "retail", "markets"]
REGIONS = ["IN", "US", "EU", "UK"]
RISK = ["low", "med", "high"]
ENTITIES = ["Prime Wealth Desk", "Retail Ops", "Markets Support", "Compliance Desk"]

CATEGORIES = {
    "kyc": [
        "KYC onboarding checklist",
        "PEP and sanctions screening protocol",
        "Beneficial ownership threshold guidance",
        "Document re-verification cycle",
        "Address mismatch handling script",
        "Source of funds evidence matrix",
    ],
    "payments": [
        "Domestic wire cutoff windows",
        "International SWIFT recall procedure",
        "Beneficiary mismatch escalation",
        "Returned wire investigation",
        "Payment hold release flow",
        "Urgent payment amendment steps",
    ],
    "cards": [
        "Lost card immediate response",
        "Card dispute intake checklist",
        "Chargeback evidence standards",
        "Card fraud claim timeline",
        "Card replacement rush fulfillment",
        "Merchant reversal follow-up",
    ],
    "access": [
        "MFA reset identity controls",
        "Account lockout recovery",
        "Password compromise response",
        "Secure callback authentication",
        "Session timeout troubleshooting",
        "Device trust revocation",
    ],
    "fraud": [
        "Fraud triage verification script",
        "High-risk alert escalation",
        "Temporary account hold policy",
        "Impersonation claim workflow",
        "Suspicious transfer response",
        "After-hours fraud handoff",
    ],
    "trading": [
        "Order pending status playbook",
        "Market hours and holiday coverage",
        "Settlement cycle guidance",
        "Trade amendment restrictions",
        "Rejected order clarification",
        "Corporate action inquiry handling",
    ],
    "fees": [
        "Maintenance fee disclosure policy",
        "Brokerage fee schedule FAQ",
        "FX markup communication",
        "Dormancy charge waiver rules",
        "Advisory fee dispute handling",
        "Statement fee explanation script",
    ],
    "complaints": [
        "Complaint intake SLA matrix",
        "Regulatory complaint language",
        "Escalation to senior resolution desk",
        "Root-cause classification",
        "Written response drafting standards",
        "Complaint closure confirmation",
    ],
    "privacy": [
        "PII redaction on calls",
        "Call recording consent script",
        "Data subject request routing",
        "Cross-border data transfer note",
        "Email masking requirements",
        "Sensitive note retention limits",
    ],
    "ops": [
        "Outage communication script",
        "Major incident bridge flow",
        "After-call work checklist",
        "Queue overflow mitigation",
        "Manual fallback transaction log",
        "Shift handover template",
    ],
}


def make_text(title: str, category: str, region: str, product: str, risk_level: str) -> str:
    entity_a, entity_b = random.sample(ENTITIES, 2)
    paragraphs = [
        f"This fictional guidance covers {title.lower()} for {product} operations in the {region} region.",
        f"Agents should first authenticate the caller and confirm permitted disclosure boundaries before sharing account-specific context.",
        f"{entity_a} coordinates first-line handling while {entity_b} validates policy exceptions and audit notes.",
        f"For {category} scenarios, capture timeline details, transaction references, and customer intent in a structured case note.",
        "If risk signals are elevated, pause irreversible actions, trigger supervisor review, and apply a temporary hold where policy allows.",
        "Always present expected timelines, next checkpoints, and customer-safe language that avoids legal over-promising.",
        "When escalation is required, include prior verification steps and attach only minimum necessary PII under compliance controls.",
        "Conclude by confirming callback path, documenting consent statements, and tagging the case for quality monitoring.",
        f"Use the {entity_a} script wording to acknowledge urgency, then restate the request with neutral language and avoid assumptions about liability.",
        "Record whether this issue is first contact or repeat contact, and identify any prior ticket IDs before opening new workflow actions.",
        "For callbacks, disclose only queue expectations and do not provide private balance, card, or account values until identity checks complete.",
        "If customers challenge policy outcomes, provide complaint options, internal escalation path, and expected service-level windows.",
        f"Coordinate with {entity_b} for any exception that crosses cross-border transfer, sanctions, or unusual trading behavior flags.",
        "Add a short recap in plain language: what was requested, what was completed now, and what remains pending with target timing.",
        "When notes include personal data, mask nonessential fields and keep only minimum details needed for downstream review teams.",
        "Before closing the interaction, verify the best channel for updates and remind customers that official confirmations are sent securely.",
    ]
    return "\n\n".join(paragraphs)


def build_docs() -> list[dict]:
    docs: list[dict] = []
    base_date = date(2025, 1, 15)
    for category, titles in CATEGORIES.items():
        for idx, title in enumerate(titles, start=1):
            product = PRODUCTS[(idx + len(category)) % len(PRODUCTS)]
            region = REGIONS[(idx * 2 + len(title)) % len(REGIONS)]
            risk_level = RISK[(idx + len(title)) % len(RISK)]
            doc_type = DOC_TYPES[(idx + len(category) + len(title)) % len(DOC_TYPES)]
            doc_id = f"{category}_{idx:03d}"
            last_updated = (base_date + timedelta(days=(idx * 17 + len(category)) % 320)).isoformat()
            docs.append(
                {
                    "doc_id": doc_id,
                    "title": title,
                    "doc_type": doc_type,
                    "product": product,
                    "region": region,
                    "risk_level": risk_level,
                    "last_updated": last_updated,
                    "source": f"kb:{category}:{idx:03d}",
                    "text": make_text(title, category, region, product, risk_level),
                }
            )
    return docs


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    docs = build_docs()

    for doc in docs:
        out_path = OUT_DIR / f"{doc['doc_id']}.json"
        out_path.write_text(json.dumps(doc, indent=2), encoding="utf-8")

    print(f"Generated {len(docs)} fictional docs in {OUT_DIR}")


if __name__ == "__main__":
    main()
