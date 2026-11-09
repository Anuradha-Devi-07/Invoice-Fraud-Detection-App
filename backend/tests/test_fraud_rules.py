from datetime import date

from app.agents.fraud_detector import (
    check_approval_limit,
    check_duplicates,
    check_price_history,
    check_vendor,
    run_rules,
)
from app.agents.matching import find_vendor

from .helpers import make_invoice, make_vendor

TODAY = date(2026, 11, 6)


def codes(findings):
    return {f["code"] for f in findings}


def test_clean_invoice_passes_all_rules():
    prior = [{"invoice_number": "SLS-1001", "total": 5000.0, "invoice_date": "2026-05-01", "source": "history"}]
    avg = {"TMT Bar 12mm (12m)": 910.0}
    assert run_rules(make_invoice(), make_vendor(), prior, avg, TODAY) == []


def test_unknown_vendor():
    assert codes(check_vendor(make_invoice(), None, TODAY)) == {"UNKNOWN_VENDOR"}


def test_unapproved_vendor():
    assert "UNAPPROVED_VENDOR" in codes(check_vendor(make_invoice(), make_vendor(approved=False), TODAY))


def test_bank_account_changed_is_critical():
    found = check_vendor(make_invoice(bank_account="999999999999"), make_vendor(), TODAY)
    assert [(f["code"], f["severity"]) for f in found] == [("BANK_ACCOUNT_CHANGED", "critical")]


def test_bank_account_with_spaces_matches():
    assert check_vendor(make_invoice(bank_account="1234 5678 9012"), make_vendor(), TODAY) == []


def test_tax_id_mismatch():
    assert "TAX_ID_MISMATCH" in codes(check_vendor(make_invoice(vendor_tax_id="33ZZZZZ0000Z1Z0"), make_vendor(), TODAY))


def test_new_vendor():
    assert "NEW_VENDOR" in codes(check_vendor(make_invoice(), make_vendor(created_at="2026-10-30"), TODAY))


def test_exact_duplicate():
    prior = [{"invoice_number": "sls-1101", "total": 1.0, "invoice_date": "2026-01-01", "source": "history"}]
    assert codes(check_duplicates(make_invoice(), prior)) == {"DUPLICATE_INVOICE"}


def test_near_duplicate_same_amount():
    prior = [{"invoice_number": "SLS-1101", "total": 10856.0, "invoice_date": "2026-03-01", "source": "history"}]
    assert codes(check_duplicates(make_invoice(invoice_number="SLS-1101A"), prior)) == {"POSSIBLE_DUPLICATE"}


def test_similar_number_different_amount_is_fine():
    prior = [{"invoice_number": "SLS-1101", "total": 50000.0, "invoice_date": "2026-03-01", "source": "history"}]
    assert check_duplicates(make_invoice(invoice_number="SLS-1101A"), prior) == []


def test_same_amount_recent():
    prior = [{"invoice_number": "SLS-1050", "total": 10856.0, "invoice_date": "2026-10-20", "source": "processed"}]
    assert codes(check_duplicates(make_invoice(), prior)) == {"SAME_AMOUNT_RECENT"}


def test_price_above_history():
    avg = {"TMT Bar 12mm (12m)": 700.0}
    assert codes(check_price_history(make_invoice(), avg)) == {"PRICE_ABOVE_HISTORY"}


def test_price_slightly_above_history_is_fine():
    avg = {"TMT Bar 12mm (12m)": 850.0}
    assert check_price_history(make_invoice(), avg) == []


def test_just_under_approval_limit():
    assert codes(check_approval_limit(489000.0)) == {"JUST_UNDER_APPROVAL_LIMIT"}
    assert check_approval_limit(300000.0) == []
    assert check_approval_limit(500000.0) == []


def test_find_vendor_fuzzy():
    vendors = [make_vendor(), make_vendor(id=2, name="Kaveri Packaging Co")]
    assert find_vendor("Kaveri Packaging Co.", vendors)["id"] == 2
    assert find_vendor("Quick Trade Enterprises", vendors) is None
