"""LangGraph workflow wiring the five agents together.

START -> extract -(retry)-> extract
            |  (fails 3x) -> needs_review -> END
            v
         validate -> detect_fraud -> score_risk
                                       |
          score <= 30 -> auto_approve ---------> END
          31 - 70     -> human_review (interrupt, resumed by a reviewer) -> END
          > 70        -> block_and_alert ------> END
"""

import functools
from datetime import datetime, timezone
import logging
from typing import Callable

from langgraph.errors import GraphBubbleUp
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from ..agents import approver, extractor, fraud_detector, risk_scorer, validator
from ..agents.matching import find_vendor
from ..config import settings
from ..db import database as db
from ..llm import LLMError
from . import routing
from .state import InvoiceState

log = logging.getLogger("workflow")


def _summary(update: dict) -> dict:
    """Small audit-log payload for a node's output."""
    out = {}
    if "extracted" in update and update["extracted"]:
        e = update["extracted"]
        out.update(invoice_number=e.get("invoice_number"), vendor=e.get("vendor_name"), total=e.get("total"))
    for key in ("mismatches", "findings"):
        if key in update:
            out[key] = [f"{f['severity']}: {f['code']}" for f in update[key]]
    if "risk" in update:
        out.update(score=update["risk"]["score"], band=update["risk"]["band"])
    if "status" in update:
        out["status"] = update["status"]
    if update.get("decision"):
        d = update["decision"]
        out.update(action=d.get("action"), by=d.get("by_name"), note=d.get("note"))
    return out


def node(name: str) -> Callable:
    """Wrap a node: write started/completed/failed rows to audit_log and turn exceptions into state errors."""

    def decorator(fn: Callable[[InvoiceState], dict]) -> Callable[[InvoiceState], dict]:
        @functools.wraps(fn)
        def wrapper(state: InvoiceState) -> dict:
            invoice_id = state["invoice_id"]
            db.add_audit(invoice_id, name, "started")
            try:
                update = fn(state) or {}
            except GraphBubbleUp:  # interrupt() for human review - not an error
                raise
            except Exception as e:  # noqa: BLE001 - any agent failure becomes a review case
                log.exception("Node %s failed for invoice %s", name, invoice_id)
                db.add_audit(invoice_id, name, "failed", {"error": str(e)})
                return {"error": f"{name}: {e}"}
            if update.get("error"):
                db.add_audit(invoice_id, name, "failed", {"error": update["error"]})
            else:
                db.add_audit(invoice_id, name, "completed", _summary(update))
            return update

        return wrapper

    return decorator


# Agent nodes -------------------------------------------------------------------------

@node("extract")
def extract_node(state: InvoiceState) -> dict:
    attempts = state.get("extract_attempts", 0) + 1
    try:
        invoice = extractor.extract(state["file_path"]).model_dump()
    except LLMError as e:
        return {"extract_attempts": attempts, "error": f"extract: {e}"}
    db.update_invoice(
        state["invoice_id"], extracted=invoice, invoice_number=invoice["invoice_number"],
        vendor_name=invoice["vendor_name"], po_number=invoice["po_number"],
        invoice_date=invoice["invoice_date"], total=invoice["total"], error=None,
    )
    return {"extract_attempts": attempts, "extracted": invoice, "error": None}


@node("validate")
def validate_node(state: InvoiceState) -> dict:
    invoice = state["extracted"]
    vendor = find_vendor(invoice["vendor_name"], db.get_vendors())
    po = db.get_po(invoice["po_number"]) if invoice.get("po_number") else None
    mismatches = validator.validate_against_po(invoice, po, vendor)
    db.update_invoice(state["invoice_id"], vendor_id=vendor["id"] if vendor else None, mismatches=mismatches)
    return {"vendor": vendor, "mismatches": mismatches}


@node("detect_fraud")
def detect_fraud_node(state: InvoiceState) -> dict:
    invoice, vendor = state["extracted"], state.get("vendor")
    prior = db.get_prior_invoices(vendor["id"] if vendor else None, invoice["vendor_name"], state["invoice_id"])
    avg_prices = db.get_average_prices(vendor["id"]) if vendor else {}
    findings = fraud_detector.run_rules(invoice, vendor, prior, avg_prices)
    try:
        findings += fraud_detector.llm_review(invoice, vendor, prior, findings + state.get("mismatches", []))
    except LLMError as e:  # rules still count if the LLM review is unavailable
        log.warning("LLM fraud review skipped for invoice %s: %s", state["invoice_id"], e)
    db.update_invoice(state["invoice_id"], findings=findings)
    return {"findings": findings}


@node("score_risk")
def score_risk_node(state: InvoiceState) -> dict:
    all_findings = state.get("mismatches", []) + state.get("findings", [])
    score = risk_scorer.compute_score(all_findings)
    risk_band = risk_scorer.band(score)
    explanation = risk_scorer.explain(state["extracted"], all_findings, score)
    db.update_invoice(state["invoice_id"], risk_score=score, risk_band=risk_band, explanation=explanation)
    return {"risk": {"score": score, "band": risk_band, "explanation": explanation}}


@node("auto_approve")
def auto_approve_node(state: InvoiceState) -> dict:
    db.update_invoice(state["invoice_id"], status="approved")
    return {"status": "approved"}


@node("block_and_alert")
def block_and_alert_node(state: InvoiceState) -> dict:
    db.update_invoice(state["invoice_id"], status="blocked")
    _alert("blocked", state)
    return {"status": "blocked"}


def _alert(kind: str, state: InvoiceState) -> None:
    """Email the active admins and record the result in the audit log (never fails the workflow)."""
    findings = state.get("mismatches", []) + state.get("findings", [])
    result = approver.send_alert(
        kind, state["invoice_id"], state["extracted"], state["risk"], findings, db.list_admin_emails()
    )
    db.add_audit(state["invoice_id"], "email_alert", "completed" if result["sent"] else "failed", result)


@node("human_review")
def human_review_node(state: InvoiceState) -> dict:
    invoice_id = state["invoice_id"]
    row = db.get_invoice(invoice_id)
    if row and row["status"] == "processing":  # first pass (this node re-runs when resumed)
        db.update_invoice(invoice_id, status="in_review")
        db.add_audit(invoice_id, "human_review", "waiting", {"score": state["risk"]["score"]})
        if settings.alert_on_review:
            _alert("review", state)

    decision = interrupt({"invoice_id": invoice_id, "risk": state["risk"]})

    status = "approved" if decision.get("action") == "approve" else "rejected"
    db.update_invoice(
        invoice_id, status=status, decision_note=decision.get("note"),
        decided_by=decision.get("by"), decided_at=datetime.now(timezone.utc),
    )
    return {"status": status, "decision": decision}


@node("needs_review")
def needs_review_node(state: InvoiceState) -> dict:
    db.update_invoice(state["invoice_id"], status="needs_review", error=state.get("error"))
    return {"status": "needs_review"}


# Graph ---------------------------------------------------------------------------------

def build_graph(checkpointer):
    g = StateGraph(InvoiceState)
    g.add_node("extract", extract_node)
    g.add_node("validate", validate_node)
    g.add_node("detect_fraud", detect_fraud_node)
    g.add_node("score_risk", score_risk_node)
    g.add_node("auto_approve", auto_approve_node)
    g.add_node("human_review", human_review_node)
    g.add_node("block_and_alert", block_and_alert_node)
    g.add_node("needs_review", needs_review_node)

    g.add_edge(START, "extract")
    g.add_conditional_edges("extract", routing.after_extract,
                            {"retry": "extract", "fail": "needs_review", "ok": "validate"})
    g.add_conditional_edges("validate", routing.ok_or_fail, {"ok": "detect_fraud", "fail": "needs_review"})
    g.add_conditional_edges("detect_fraud", routing.ok_or_fail, {"ok": "score_risk", "fail": "needs_review"})
    g.add_conditional_edges("score_risk", routing.after_score, {
        "auto_approve": "auto_approve", "human_review": "human_review",
        "block_and_alert": "block_and_alert", "needs_review": "needs_review",
    })
    for terminal in ("auto_approve", "human_review", "block_and_alert", "needs_review"):
        g.add_edge(terminal, END)
    return g.compile(checkpointer=checkpointer)
