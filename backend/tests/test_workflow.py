"""Runs the real LangGraph workflow with an in-memory checkpointer, fake DB and fake LLM."""

import sys
import types

import pytest

# The workflow module imports the DB layer. The tests replace it with FakeDB anyway, so if the
# psycopg driver can't load on this machine, register an empty stand-in module.
try:
    import app.db.database  # noqa: F401
except ImportError:
    sys.modules["app.db.database"] = types.ModuleType("app.db.database")

from langgraph.checkpoint.memory import InMemorySaver  # noqa: E402
from langgraph.types import Command  # noqa: E402

from app.graph import workflow  # noqa: E402
from app.llm import LLMError  # noqa: E402
from app.models import ExtractedInvoice  # noqa: E402

from .helpers import make_invoice, make_po, make_vendor  # noqa: E402


class FakeDB:
    def __init__(self, vendor=None, po=None, prior=None):
        self.invoice = {"id": 1, "status": "processing"}
        self.audit = []
        self.vendor, self.po, self.prior = vendor or make_vendor(), po or make_po(), prior or []

    def add_audit(self, invoice_id, step, status, detail=None):
        self.audit.append((step, status))

    def update_invoice(self, invoice_id, **fields):
        self.invoice.update(fields)

    def get_invoice(self, invoice_id):
        return dict(self.invoice)

    def get_vendors(self):
        return [self.vendor]

    def get_po(self, number):
        return self.po

    def get_prior_invoices(self, *args):
        return self.prior

    def get_average_prices(self, vendor_id):
        return {}


@pytest.fixture
def run(monkeypatch):
    def _run(invoice: dict | None = None, extract_errors: int = 0, **db_kwargs):
        fake_db = FakeDB(**db_kwargs)
        calls = {"extract": 0}

        def fake_extract(path):
            calls["extract"] += 1
            if calls["extract"] <= extract_errors:
                raise LLMError("temporary failure")
            return ExtractedInvoice(**(invoice or make_invoice()))

        monkeypatch.setattr(workflow, "db", fake_db)
        monkeypatch.setattr(workflow.extractor, "extract", fake_extract)
        monkeypatch.setattr(workflow.fraud_detector, "llm_review", lambda *a: [])
        monkeypatch.setattr(workflow.risk_scorer, "explain", lambda *a: "explanation")

        graph = workflow.build_graph(InMemorySaver())
        config = {"configurable": {"thread_id": "t1"}}
        graph.invoke({"invoice_id": 1, "file_path": "x.pdf", "extract_attempts": 0}, config)
        return graph, config, fake_db, calls

    return _run


def test_clean_invoice_is_auto_approved(run):
    _, _, db, _ = run()
    assert db.invoice["status"] == "approved"
    assert db.invoice["risk_score"] == 0
    assert [s for s, st in db.audit if st == "completed"] == [
        "extract", "validate", "detect_fraud", "score_risk", "auto_approve"]


def test_bank_change_is_blocked(run):
    _, _, db, _ = run(invoice=make_invoice(bank_account="999999999999"))
    assert db.invoice["status"] == "blocked"


def test_medium_risk_pauses_then_resumes(run):
    graph, config, db, _ = run(vendor=make_vendor(approved=False))
    assert db.invoice["status"] == "in_review"
    assert graph.get_state(config).next == ("human_review",)

    graph.invoke(Command(resume={"action": "reject", "note": "Vendor not onboarded"}), config)
    assert db.invoice["status"] == "rejected"
    assert db.invoice["decision_note"] == "Vendor not onboarded"


def test_extraction_retries_then_succeeds(run):
    _, _, db, calls = run(extract_errors=2)
    assert calls["extract"] == 3
    assert db.invoice["status"] == "approved"


def test_extraction_gives_up_after_three_attempts(run):
    _, _, db, calls = run(extract_errors=5)
    assert calls["extract"] == 3
    assert db.invoice["status"] == "needs_review"
