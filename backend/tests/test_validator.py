from app.agents.validator import validate_against_po

from .helpers import make_invoice, make_po, make_vendor


def codes(findings):
    return {f["code"] for f in findings}


def test_clean_invoice_has_no_mismatches():
    assert validate_against_po(make_invoice(), make_po(), make_vendor()) == []


def test_missing_po_number():
    assert codes(validate_against_po(make_invoice(po_number=None), None, make_vendor())) == {"NO_PO"}


def test_po_not_found():
    assert codes(validate_against_po(make_invoice(), None, make_vendor())) == {"PO_NOT_FOUND"}


def test_price_within_tolerance_passes():
    inv = make_invoice(line_items=[{"description": "TMT Bar 12mm (12m)", "quantity": 10,
                                    "unit_price": 935.0, "amount": 9350.0}],
                       tax=1683.0, total=11033.0)
    assert validate_against_po(inv, make_po(), make_vendor()) == []


def test_price_above_po_is_flagged():
    inv = make_invoice(line_items=[{"description": "TMT Bar 12mm (12m)", "quantity": 10,
                                    "unit_price": 1242.0, "amount": 12420.0}],
                       tax=2235.6, total=14655.6)
    assert "PRICE_ABOVE_PO" in codes(validate_against_po(inv, make_po(), make_vendor()))


def test_quantity_above_receipt_is_flagged():
    po = make_po(receipts=[{"description": "TMT Bar 12mm (12m)", "quantity_received": 6.0}])
    assert "QTY_EXCEEDS_RECEIPT" in codes(validate_against_po(make_invoice(), po, make_vendor()))


def test_line_not_on_po():
    inv = make_invoice(line_items=[{"description": "Gold Plated Widget", "quantity": 1,
                                    "unit_price": 9200.0, "amount": 9200.0}])
    assert "LINE_NOT_ON_PO" in codes(validate_against_po(inv, make_po(), make_vendor()))


def test_po_from_other_vendor():
    assert "PO_VENDOR_MISMATCH" in codes(validate_against_po(make_invoice(), make_po(vendor_id=99), make_vendor()))


def test_total_mismatch():
    assert "TOTAL_MISMATCH" in codes(validate_against_po(make_invoice(total=15000.0), make_po(), make_vendor()))


def test_description_matching_is_fuzzy():
    inv = make_invoice(line_items=[{"description": "TMT bar 12 mm (12m)", "quantity": 10,
                                    "unit_price": 920.0, "amount": 9200.0}])
    assert validate_against_po(inv, make_po(), make_vendor()) == []
