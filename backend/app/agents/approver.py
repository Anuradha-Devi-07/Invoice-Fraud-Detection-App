"""Approver agent: routes an invoice by risk band and raises alerts."""

import logging

log = logging.getLogger("approver")

ROUTES = {"low": "auto_approve", "medium": "human_review", "high": "block_and_alert"}


def route_for_band(risk_band: str) -> str:
    return ROUTES[risk_band]


def send_alert(invoice_id: int, invoice: dict, risk: dict) -> None:
    """Notify finance about a blocked invoice. Console/log for now; swap in Slack or email here."""
    log.warning(
        "BLOCKED invoice #%s %s from %s, total %s, risk %s: %s",
        invoice_id, invoice.get("invoice_number"), invoice.get("vendor_name"),
        invoice.get("total"), risk.get("score"), risk.get("explanation"),
    )
