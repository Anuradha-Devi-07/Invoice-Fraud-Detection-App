"""Fraud Detector agent: deterministic rule checks + Gemini review for anything the rules miss.

The rule functions are pure (no DB, no LLM) so they can be unit-tested.
"""

import json
from datetime import date

from ..config import settings
from ..llm import structured
from ..models import LLMReview, finding
from .matching import best_match, similarity

SOURCE = "rules"


def _parse_date(value: str | None) -> date | None:
    try:
        return date.fromisoformat(value) if value else None
    except ValueError:
        return None


def check_vendor(invoice: dict, vendor: dict | None, today: date | None = None) -> list[dict]:
    today = today or date.today()
    if vendor is None:
        return [finding("UNKNOWN_VENDOR", "critical",
                        f"'{invoice.get('vendor_name')}' is not in the vendor master.", SOURCE)]
    results = []
    if not vendor["approved"]:
        results.append(finding("UNAPPROVED_VENDOR", "high", f"{vendor['name']} is not an approved vendor.", SOURCE))
    if invoice.get("bank_account") and invoice["bank_account"].replace(" ", "") != vendor["bank_account"]:
        results.append(finding(
            "BANK_ACCOUNT_CHANGED", "critical",
            f"Bank account {invoice['bank_account']} differs from the account on file "
            f"(ending {vendor['bank_account'][-4:]}).", SOURCE))
    if invoice.get("vendor_tax_id") and invoice["vendor_tax_id"].replace(" ", "").upper() != vendor["tax_id"].upper():
        results.append(finding("TAX_ID_MISMATCH", "high",
                               f"GSTIN {invoice['vendor_tax_id']} does not match the vendor master.", SOURCE))
    created = _parse_date(vendor.get("created_at"))
    if created and (today - created).days < settings.new_vendor_days:
        results.append(finding("NEW_VENDOR", "low", f"Vendor was created {(today - created).days} days ago.", SOURCE))
    return results


def check_duplicates(invoice: dict, prior: list[dict]) -> list[dict]:
    """Compare with paid history and other processed invoices from the same vendor."""
    number = (invoice.get("invoice_number") or "").strip()
    total = invoice.get("total") or 0.0
    inv_date = _parse_date(invoice.get("invoice_date"))

    for p in prior:
        if p["invoice_number"].strip().upper() == number.upper():
            return [finding("DUPLICATE_INVOICE", "critical",
                            f"Invoice {number} was already received ({p['source']}, {p['invoice_date']}).", SOURCE)]

    results = []
    for p in prior:
        same_amount = abs((p["total"] or 0.0) - total) <= max(1.0, 0.01 * total)
        if not same_amount:
            continue
        if similarity(p["invoice_number"], number) >= settings.duplicate_fuzzy_ratio:
            results.append(finding(
                "POSSIBLE_DUPLICATE", "high",
                f"Same amount as invoice {p['invoice_number']} with a near-identical number.", SOURCE))
            break
        p_date = _parse_date(p["invoice_date"])
        if inv_date and p_date and abs((inv_date - p_date).days) <= settings.duplicate_window_days:
            results.append(finding(
                "SAME_AMOUNT_RECENT", "medium",
                f"Same amount as invoice {p['invoice_number']} from {p['invoice_date']}.", SOURCE))
            break
    return results


def check_price_history(invoice: dict, avg_prices: dict[str, float]) -> list[dict]:
    results = []
    for item in invoice.get("line_items", []):
        match = best_match(item["description"], list(avg_prices))
        if match is None or avg_prices[match] <= 0:
            continue
        increase = (item["unit_price"] - avg_prices[match]) / avg_prices[match]
        if increase > settings.price_history_threshold:
            results.append(finding(
                "PRICE_ABOVE_HISTORY", "high",
                f"'{match}' at {item['unit_price']:,.2f} is {increase:.0%} above this vendor's "
                f"average of {avg_prices[match]:,.2f}.", SOURCE))
    return results


def check_approval_limit(total: float | None) -> list[dict]:
    limit = settings.approval_limit
    if total and limit * (1 - settings.just_under_pct) <= total < limit:
        return [finding("JUST_UNDER_APPROVAL_LIMIT", "medium",
                        f"Total {total:,.2f} is just below the approval limit of {limit:,.0f}.", SOURCE)]
    return []


def run_rules(invoice: dict, vendor: dict | None, prior: list[dict], avg_prices: dict[str, float],
              today: date | None = None) -> list[dict]:
    return (check_vendor(invoice, vendor, today)
            + check_duplicates(invoice, prior)
            + check_price_history(invoice, avg_prices)
            + check_approval_limit(invoice.get("total")))


# LLM review ---------------------------------------------------------------------------

LLM_SYSTEM = """You are a fraud analyst in an accounts payable team. Automated rules have already
checked this invoice. Look for additional red flags the rules do not cover, for example: vague or
generic line descriptions, amounts that look deliberately rounded, line amounts that do not equal
quantity x unit price, a date in the future or on a weekend, or anything else unusual for this vendor.

Be conservative: report only concrete, specific problems you can point to in the data. Do not repeat
issues already listed in rule_findings. Return an empty list when nothing else is wrong; most invoices
are legitimate."""


def llm_review(invoice: dict, vendor: dict | None, prior: list[dict], rule_findings: list[dict]) -> list[dict]:
    payload = {
        "today": date.today().isoformat(),
        "invoice": invoice,
        "vendor_master": vendor,
        "recent_invoices_from_vendor": prior[-10:],
        "rule_findings": rule_findings,
    }
    review = structured(json.dumps(payload, default=str, indent=2), LLMReview, LLM_SYSTEM)
    already = {f["code"] for f in rule_findings}
    return [finding(f.code, f.severity, f.message, "llm") for f in review.findings if f.code not in already]
