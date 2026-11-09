"""Shared state passed between the LangGraph agent nodes."""

from typing import TypedDict


class InvoiceState(TypedDict, total=False):
    invoice_id: int
    file_path: str

    extract_attempts: int
    extracted: dict | None          # ExtractedInvoice.model_dump()
    vendor: dict | None             # matched vendor master record
    mismatches: list[dict]          # Validator findings
    findings: list[dict]            # Fraud Detector findings (rules + LLM)
    risk: dict                      # {"score", "band", "explanation"}
    status: str                     # final invoice status
    decision: dict | None           # human reviewer decision
    error: str | None
