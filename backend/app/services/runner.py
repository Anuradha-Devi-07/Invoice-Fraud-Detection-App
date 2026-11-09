"""Runs and resumes the LangGraph workflow for an invoice (used by the API and the CLI)."""

import logging
import threading

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from ..config import settings
from ..db import database as db
from ..graph.workflow import build_graph

log = logging.getLogger("runner")

_graph = None
_lock = threading.Lock()


def get_graph():
    """Build the compiled graph once, with a Postgres checkpointer so paused reviews survive restarts."""
    global _graph
    with _lock:
        if _graph is None:
            pool = ConnectionPool(
                settings.database_url,
                max_size=10,
                kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
                open=True,
            )
            checkpointer = PostgresSaver(pool)
            checkpointer.setup()
            _graph = build_graph(checkpointer)
        return _graph


def _config(invoice: dict) -> dict:
    return {"configurable": {"thread_id": invoice["thread_id"]}}


def run_invoice(invoice_id: int) -> str:
    """Process one invoice through the agents. Returns the resulting status."""
    invoice = db.get_invoice(invoice_id)
    if invoice is None:
        raise ValueError(f"Invoice {invoice_id} not found")
    try:
        get_graph().invoke(
            {"invoice_id": invoice_id, "file_path": invoice["file_path"], "extract_attempts": 0},
            _config(invoice),
        )
    except Exception as e:  # noqa: BLE001 - never leave an invoice stuck in 'processing'
        log.exception("Workflow crashed for invoice %s", invoice_id)
        db.update_invoice(invoice_id, status="failed", error=str(e))
    return db.get_invoice(invoice_id)["status"]


def resume_invoice(invoice_id: int, action: str, note: str | None, reviewer: dict | None = None) -> str:
    """Resume a paused human_review step with the reviewer's decision."""
    invoice = db.get_invoice(invoice_id)
    if invoice is None:
        raise ValueError(f"Invoice {invoice_id} not found")
    decision = {"action": action, "note": note}
    if reviewer:
        decision.update(by=reviewer["id"], by_name=reviewer["name"])
    get_graph().invoke(Command(resume=decision), _config(invoice))
    return db.get_invoice(invoice_id)["status"]
