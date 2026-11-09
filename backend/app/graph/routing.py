"""Conditional-edge functions for the workflow (pure, so they are easy to test)."""

from ..agents.approver import route_for_band
from .state import InvoiceState

MAX_EXTRACT_ATTEMPTS = 3


def after_extract(state: InvoiceState) -> str:
    if state.get("error"):
        return "retry" if state.get("extract_attempts", 0) < MAX_EXTRACT_ATTEMPTS else "fail"
    return "ok"


def ok_or_fail(state: InvoiceState) -> str:
    return "fail" if state.get("error") else "ok"


def after_score(state: InvoiceState) -> str:
    if state.get("error"):
        return "needs_review"
    return route_for_band(state["risk"]["band"])
