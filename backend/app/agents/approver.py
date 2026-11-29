"""Approver agent: routes an invoice by risk band and raises alerts."""

import logging

from ..services import notify

log = logging.getLogger("approver")

ROUTES = {"low": "auto_approve", "medium": "human_review", "high": "block_and_alert"}


def route_for_band(risk_band: str) -> str:
    return ROUTES[risk_band]


def send_alert(kind: str, invoice_id: int, invoice: dict, risk: dict, findings: list[dict], recipients: list[str]) -> dict:
    """Log the event and email the finance admins. Returns a summary for the audit log; never raises."""
    log.warning(
        "%s invoice #%s %s from %s, total %s, risk %s",
        "BLOCKED" if kind == "blocked" else "REVIEW", invoice_id, invoice.get("invoice_number"),
        invoice.get("vendor_name"), invoice.get("total"), risk.get("score"),
    )
    return notify.alert_admins(kind, invoice_id, invoice, risk, findings, recipients)
