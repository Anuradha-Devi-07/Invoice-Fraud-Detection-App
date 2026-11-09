"""Validator agent: 3-way match of invoice vs purchase order vs goods receipt.

`validate_against_po` is pure (no DB) so it can be unit-tested.
"""

from collections import defaultdict

from ..config import settings
from ..models import finding
from .matching import best_match

SOURCE = "validator"


def validate_against_po(invoice: dict, po: dict | None, vendor: dict | None) -> list[dict]:
    """Compare an extracted invoice with its PO and goods receipts. Returns findings."""
    results: list[dict] = []

    if not invoice.get("po_number"):
        return [finding("NO_PO", "medium", "Invoice does not reference a purchase order.", SOURCE)]
    if po is None:
        return [finding("PO_NOT_FOUND", "high",
                        f"Purchase order {invoice['po_number']} does not exist.", SOURCE)]

    if vendor is not None and po["vendor_id"] != vendor["id"]:
        results.append(finding("PO_VENDOR_MISMATCH", "high",
                               f"PO {po['po_number']} belongs to a different vendor.", SOURCE))

    po_lines = {line["description"]: line for line in po["lines"]}
    received: dict[str, float] = defaultdict(float)
    for r in po["receipts"]:
        received[r["description"]] += r["quantity_received"]

    for item in invoice.get("line_items", []):
        desc = item["description"]
        match = best_match(desc, list(po_lines))
        if match is None:
            results.append(finding("LINE_NOT_ON_PO", "high", f"'{desc}' is not on PO {po['po_number']}.", SOURCE))
            continue

        po_price = po_lines[match]["unit_price"]
        if po_price > 0:
            diff = (item["unit_price"] - po_price) / po_price
            if diff > settings.price_tolerance:
                results.append(finding(
                    "PRICE_ABOVE_PO", "high",
                    f"'{match}' billed at {item['unit_price']:,.2f} vs PO price {po_price:,.2f} "
                    f"(+{diff:.0%}).", SOURCE))
            elif diff < -settings.price_tolerance:
                results.append(finding(
                    "PRICE_BELOW_PO", "low",
                    f"'{match}' billed at {item['unit_price']:,.2f} vs PO price {po_price:,.2f}.", SOURCE))

        got = received.get(match, 0.0)
        if item["quantity"] > got + 1e-6:
            results.append(finding(
                "QTY_EXCEEDS_RECEIPT", "high",
                f"'{match}' invoiced quantity {item['quantity']:g} but only {got:g} received.", SOURCE))
        elif item["quantity"] > po_lines[match]["quantity"] + 1e-6:
            results.append(finding(
                "QTY_EXCEEDS_PO", "medium",
                f"'{match}' invoiced quantity {item['quantity']:g} exceeds PO quantity "
                f"{po_lines[match]['quantity']:g}.", SOURCE))

    results.extend(check_arithmetic(invoice))
    return results


def check_arithmetic(invoice: dict) -> list[dict]:
    lines_total = sum(i["amount"] for i in invoice.get("line_items", []))
    expected = lines_total + (invoice.get("tax") or 0.0)
    total = invoice.get("total") or 0.0
    if abs(expected - total) > max(1.0, 0.005 * total):
        return [finding("TOTAL_MISMATCH", "medium",
                        f"Line items + tax = {expected:,.2f} but invoice total is {total:,.2f}.", SOURCE)]
    return []
