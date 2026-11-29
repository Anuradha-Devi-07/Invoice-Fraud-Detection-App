from datetime import datetime, timezone

from app.services.report import build_invoice_report

NOW = datetime(2026, 11, 13, 10, 30, tzinfo=timezone.utc)

FULL = {
    "id": 19, "invoice_number": "CHL-1104", "vendor_name": "Chola Logistics", "status": "rejected",
    "risk_score": 60, "risk_band": "medium", "total": 15930.0, "po_number": "PO-2043", "invoice_date": "2026-10-16",
    "original_name": "inv_04.pdf", "created_at": NOW, "decided_at": NOW, "decided_by_name": "Finance Admin",
    "uploaded_by_name": "Priya (AP Clerk)", "decision_note": "Quantity <30> not received & disputed",
    "explanation": "Invoiced 30 units but only 22 were received.",
    "extracted": {
        "vendor_tax_id": "33PMCJZ8225C1ZF", "bank_name": "Axis Bank", "bank_account": "789516915699",
        "line_items": [{"description": "Pallet Handling Charge", "quantity": 30, "unit_price": 450.0, "amount": 13500.0}],
        "subtotal": 13500.0, "tax": 2430.0, "total": 15930.0,
    },
    "mismatches": [{"code": "QTY_EXCEEDS_RECEIPT", "severity": "high", "message": "30 billed, 22 received.", "source": "validator"}],
    "findings": [],
}
AUDIT = [
    {"step": "extract", "status": "started", "created_at": NOW},
    {"step": "extract", "status": "completed", "created_at": NOW},
    {"step": "human_review", "status": "waiting", "created_at": NOW},
]


def test_full_report_is_a_pdf():
    pdf = build_invoice_report(FULL, AUDIT, generated_by="Finance Admin")
    assert pdf.startswith(b"%PDF-")
    assert len(pdf) > 2000


def test_minimal_invoice_still_renders():
    pdf = build_invoice_report({"id": 3, "status": "needs_review", "error": "Gemini quota exceeded"}, [], generated_by="Anu")
    assert pdf.startswith(b"%PDF-")
