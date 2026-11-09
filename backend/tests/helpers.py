def make_invoice(**overrides) -> dict:
    invoice = {
        "invoice_number": "SLS-1101",
        "vendor_name": "Sri Lakshmi Steels",
        "vendor_tax_id": "33ABCDE1234F1Z5",
        "invoice_date": "2026-11-01",
        "po_number": "PO-2001",
        "currency": "INR",
        "line_items": [{"description": "TMT Bar 12mm (12m)", "quantity": 10, "unit_price": 920.0, "amount": 9200.0}],
        "subtotal": 9200.0,
        "tax": 1656.0,
        "total": 10856.0,
        "bank_account": "123456789012",
        "bank_name": "Indian Bank",
    }
    invoice.update(overrides)
    return invoice


def make_vendor(**overrides) -> dict:
    vendor = {
        "id": 1,
        "name": "Sri Lakshmi Steels",
        "tax_id": "33ABCDE1234F1Z5",
        "bank_account": "123456789012",
        "bank_name": "Indian Bank",
        "approved": True,
        "created_at": "2024-01-15",
    }
    vendor.update(overrides)
    return vendor


def make_po(**overrides) -> dict:
    po = {
        "id": 10,
        "po_number": "PO-2001",
        "vendor_id": 1,
        "lines": [{"description": "TMT Bar 12mm (12m)", "quantity": 10.0, "unit_price": 920.0}],
        "receipts": [{"description": "TMT Bar 12mm (12m)", "quantity_received": 10.0}],
    }
    po.update(overrides)
    return po
