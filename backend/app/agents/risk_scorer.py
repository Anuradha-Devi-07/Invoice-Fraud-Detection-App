"""Risk Scorer agent: findings -> 0-100 score, band and plain-English explanation."""

import json

from ..config import settings
from ..llm import LLMError, structured
from ..models import RiskExplanation

WEIGHTS = {"low": 10, "medium": 35, "high": 60, "critical": 80}


def compute_score(findings: list[dict]) -> int:
    """Sum severity weights (each finding code counted once), capped at 100."""
    seen: dict[str, int] = {}
    for f in findings:
        seen[f["code"]] = max(seen.get(f["code"], 0), WEIGHTS.get(f["severity"], 0))
    return min(100, sum(seen.values()))


def band(score: int) -> str:
    if score <= settings.auto_approve_max:
        return "low"
    if score <= settings.review_max:
        return "medium"
    return "high"


SYSTEM = """You explain invoice risk assessments to an accounts payable reviewer.
Write 2-4 short sentences in plain English: what was found, why it matters, and what the reviewer
should check before paying. Do not invent issues beyond the findings provided.
Write amounts with the invoice currency code, for example "INR 65,560.80"; never use the $ sign
unless the currency is USD."""


def explain(invoice: dict, findings: list[dict], score: int) -> str:
    if not findings:
        return "No issues found. The invoice matches its purchase order, goods receipt and vendor record."
    payload = {"invoice_number": invoice.get("invoice_number"), "vendor": invoice.get("vendor_name"),
               "total": invoice.get("total"), "currency": invoice.get("currency") or "INR",
               "risk_score": score, "findings": findings}
    try:
        return structured(json.dumps(payload, indent=2), RiskExplanation, SYSTEM).explanation
    except LLMError:
        return "Findings: " + " ".join(f["message"] for f in findings)
