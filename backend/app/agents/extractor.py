"""Extractor agent: invoice PDF/image -> structured ExtractedInvoice."""

from pathlib import Path

from ..llm import file_block, structured
from ..models import ExtractedInvoice

SYSTEM = """You extract data from supplier invoices for an accounts payable team.

Copy values exactly as printed on the document. Use null for a field that does not appear on the
invoice; never guess or infer a value that is not printed.
- invoice_date: format YYYY-MM-DD.
- Numbers: plain numbers, no currency symbols or thousands separators.
- bank_account: the digits exactly as printed.
- line_items: one entry per invoice line, with the description text as printed.
- tax: the total tax amount (GST/VAT); subtotal is the amount before tax."""


def extract(file_path: str | Path) -> ExtractedInvoice:
    content = [file_block(file_path), "Extract the data from this invoice."]
    return structured(content, ExtractedInvoice, SYSTEM)
