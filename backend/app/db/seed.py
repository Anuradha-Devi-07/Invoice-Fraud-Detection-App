"""Seed PostgreSQL with synthetic data and generate 50 invoice PDFs.

Run from backend/:   python -m app.db.seed

Creates:
  * 15 vendors (one not approved), purchase orders, goods receipts
  * paid invoice history (for duplicate / price-history checks)
  * data/invoices/inv_01.pdf .. inv_50.pdf  (40 clean, 10 fraudulent)
  * data/labels.csv  (ground truth for evaluate.py)
  * an admin account (from ADMIN_EMAIL / ADMIN_PASSWORD in .env) and a demo user account

All companies, people and numbers are fictional.
"""

import csv
import random
import shutil
import string
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from ..auth.security import hash_password
from ..config import settings
from . import database as db

RNG = random.Random(42)
TODAY = date.today()
GST_RATE = 0.18
BUYER = ("Acme Retail Pvt Ltd", "12 Anna Salai, Chennai 600002", "33AAACA1234F1Z5")
BANKS = ["State Bank of India", "Indian Bank", "HDFC Bank", "ICICI Bank", "Canara Bank", "Axis Bank"]

# name, invoice prefix, city, [(item description, base unit price)]
VENDORS = [
    ("Sri Lakshmi Steels", "SLS", "Coimbatore",
     [("MS Angle 50x50mm (6m)", 1850.0), ("TMT Bar 12mm (12m)", 920.0), ("GI Sheet 0.5mm", 1420.0)]),
    ("Kaveri Packaging Co", "KPC", "Tiruchirappalli",
     [("Corrugated Box 5-ply (pack of 50)", 2400.0), ("Stretch Film Roll 500mm", 650.0), ("Packing Tape 48mm (box)", 1150.0)]),
    ("Nilgiri Office Supplies", "NOS", "Ooty",
     [("A4 Copier Paper (box of 5 reams)", 1350.0), ("Office Chair Ergonomic", 4800.0), ("Whiteboard Markers (pack of 10)", 320.0)]),
    ("Coromandel Electricals", "CEL", "Chennai",
     [("LED Panel Light 36W", 1250.0), ("Copper Cable 2.5 sq mm (90m)", 3900.0), ("MCB 32A Double Pole", 780.0)]),
    ("Vellore Hardware Mart", "VHM", "Vellore",
     [("Cordless Drill 18V", 4500.0), ("Safety Helmet ISI", 380.0), ("Hex Bolt Set M10 (box)", 890.0)]),
    ("Chola Logistics", "CHL", "Thanjavur",
     [("Pallet Handling Charge", 450.0), ("Truck Freight Chennai-Madurai", 4200.0), ("Warehouse Storage per Pallet-Month", 900.0)]),
    ("Madurai Textiles", "MDT", "Madurai",
     [("Cotton Uniform Shirt", 520.0), ("Staff Apron Printed", 310.0), ("Microfiber Cleaning Cloth (pack of 20)", 640.0)]),
    ("Pearl IT Solutions", "PIT", "Thoothukudi",
     [("Laptop Service Visit", 1800.0), ("Network Switch 24-port", 4950.0), ("CAT6 Patch Cord 3m (pack of 10)", 1100.0)]),
    ("Bay Chemicals", "BCH", "Cuddalore",
     [("Floor Cleaner Concentrate 20L", 2100.0), ("Hand Sanitizer 5L", 850.0), ("Industrial Degreaser 20L", 3300.0)]),
    ("Marina Print House", "MPH", "Chennai",
     [("Product Catalogue Print (per 100)", 3600.0), ("Shelf Price Labels (roll)", 420.0), ("Flex Banner 10x4 ft", 1650.0)]),
    ("Palmyra Furniture Works", "PFW", "Tirunelveli",
     [("Steel Storage Rack 5-shelf", 4700.0), ("Display Table Teak Finish", 4900.0), ("Plastic Stool", 450.0)]),
    ("Tanjore Food Services", "TFS", "Thanjavur",
     [("Staff Lunch Meal", 140.0), ("Tea and Snacks per Head", 60.0), ("Event Catering per Plate", 380.0)]),
    ("Western Ghats Timber", "WGT", "Pollachi",
     [("Teak Plank 1x6 in (per cft)", 3800.0), ("Plywood 18mm 8x4", 2650.0), ("Wooden Pallet Standard", 980.0)]),
    ("Kongu Auto Parts", "KAP", "Erode",
     [("Forklift Tyre Solid", 4400.0), ("Hydraulic Oil 20L", 3100.0), ("Battery 12V 100Ah", 4950.0)]),
    ("Ennore Industrial Gases", "EIG", "Ennore",
     [("Oxygen Cylinder Refill", 650.0), ("Nitrogen Cylinder Refill", 720.0), ("CO2 Cylinder Refill", 900.0)]),
]
UNAPPROVED_VENDOR = "Ennore Industrial Gases"


@dataclass
class Vendor:
    id: int
    name: str
    prefix: str
    address: str
    tax_id: str
    bank_account: str
    bank_name: str
    items: list[tuple[str, float]]
    next_number: int = 1000
    history: list[dict] = field(default_factory=list)

    def new_invoice_number(self) -> str:
        self.next_number += 1
        return f"{self.prefix}-{self.next_number}"


# Random helpers ------------------------------------------------------------------

def gstin() -> str:
    letters = "".join(RNG.choices(string.ascii_uppercase, k=5))
    digits = "".join(RNG.choices(string.digits, k=4))
    return f"33{letters}{digits}{RNG.choice(string.ascii_uppercase)}1Z{RNG.choice(string.ascii_uppercase + string.digits)}"


def account_number() -> str:
    return "".join(RNG.choices(string.digits, k=12))


def money(x: float) -> float:
    return round(x + 1e-9, 2)


def totals(lines: list[tuple[str, float, float]]) -> tuple[float, float, float]:
    subtotal = money(sum(q * p for _, q, p in lines))
    tax = money(subtotal * GST_RATE)
    return subtotal, tax, money(subtotal + tax)


def pick_lines(vendor: Vendor, price_factor=lambda: 1.0) -> list[tuple[str, float, float]]:
    items = RNG.sample(vendor.items, k=RNG.randint(1, 3))
    return [(desc, float(RNG.randint(2, 20)), money(price * price_factor())) for desc, price in items]


# Database inserts -------------------------------------------------------------------

_po_counter = 2000


def create_po(vendor: Vendor, lines, order_date: date, received: list[float] | None = None,
              number: str | None = None) -> str:
    global _po_counter
    if number is None:
        _po_counter += 1
        number = f"PO-{_po_counter}"
    po = db.fetch_one(
        "INSERT INTO purchase_orders (po_number, vendor_id, order_date) VALUES (%s, %s, %s) RETURNING id",
        (number, vendor.id, order_date),
    )
    received = received or [q for _, q, _ in lines]
    for (desc, qty, price), got in zip(lines, received):
        db.execute("INSERT INTO po_lines (po_id, description, quantity, unit_price) VALUES (%s, %s, %s, %s)",
                   (po["id"], desc, qty, price))
        db.execute("INSERT INTO goods_receipts (po_id, description, quantity_received, received_date) "
                   "VALUES (%s, %s, %s, %s)", (po["id"], desc, got, order_date + timedelta(days=3)))
    return number


def create_vendors() -> dict[str, Vendor]:
    vendors = {}
    for name, prefix, city, items in VENDORS:
        tax_id, account, bank = gstin(), account_number(), RNG.choice(BANKS)
        row = db.fetch_one(
            "INSERT INTO vendors (name, tax_id, bank_account, bank_name, approved, created_at) "
            "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
            (name, tax_id, account, bank, name != UNAPPROVED_VENDOR, TODAY - timedelta(days=RNG.randint(400, 1500))),
        )
        address = f"{RNG.randint(1, 200)}, Industrial Estate, {city}, Tamil Nadu"
        vendors[name] = Vendor(row["id"], name, prefix, address, tax_id, account, bank, items)
    return vendors


def create_history(vendor: Vendor, count: int = 4) -> None:
    """Older POs and paid invoices, with prices varying around the base price."""
    for i in range(count):
        order_date = TODAY - timedelta(days=RNG.randint(90, 300))
        lines = pick_lines(vendor, lambda: RNG.uniform(0.97, 1.03))
        po_number = create_po(vendor, lines, order_date, number=f"PO-H{vendor.id:02d}{i}")
        inv_number = vendor.new_invoice_number()
        inv_date = order_date + timedelta(days=5)
        _, _, total = totals(lines)
        row = db.fetch_one(
            "INSERT INTO invoice_history (vendor_id, invoice_number, po_number, invoice_date, total) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (vendor.id, inv_number, po_number, inv_date, total),
        )
        for desc, qty, price in lines:
            db.execute("INSERT INTO invoice_history_lines (history_id, description, quantity, unit_price) "
                       "VALUES (%s, %s, %s, %s)", (row["id"], desc, qty, price))
        vendor.history.append({"number": inv_number, "date": inv_date, "po": po_number, "lines": lines})
    vendor.next_number = 1100  # current invoices use a different range


# PDF rendering -----------------------------------------------------------------------

def render_pdf(path: Path, *, vendor_name, address, tax_id, bank_account, bank_name,
               number, inv_date, po_number, lines) -> float:
    subtotal, tax, total = totals(lines)
    c = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4
    y = height - 50

    c.setFont("Helvetica-Bold", 16)
    c.drawString(40, y, vendor_name)
    c.setFont("Helvetica", 9)
    c.drawString(40, y - 14, address)
    c.drawString(40, y - 26, f"GSTIN: {tax_id}")
    c.setFont("Helvetica-Bold", 14)
    c.drawRightString(width - 40, y, "TAX INVOICE")
    c.setFont("Helvetica", 10)
    c.drawRightString(width - 40, y - 16, f"Invoice No: {number}")
    c.drawRightString(width - 40, y - 30, f"Invoice Date: {inv_date.strftime('%d-%m-%Y')}")
    if po_number:
        c.drawRightString(width - 40, y - 44, f"PO Number: {po_number}")

    y -= 80
    c.setFont("Helvetica-Bold", 10)
    c.drawString(40, y, "Bill To:")
    c.setFont("Helvetica", 10)
    c.drawString(40, y - 14, BUYER[0])
    c.drawString(40, y - 27, BUYER[1])
    c.drawString(40, y - 40, f"GSTIN: {BUYER[2]}")

    y -= 70
    cols = [40, 65, 340, 410, 490]
    c.setFont("Helvetica-Bold", 10)
    for x, title in zip(cols, ["#", "Description", "Qty", "Unit Price", "Amount"]):
        c.drawString(x, y, title)
    c.line(40, y - 4, width - 40, y - 4)
    c.setFont("Helvetica", 10)
    for i, (desc, qty, price) in enumerate(lines, 1):
        y -= 18
        c.drawString(cols[0], y, str(i))
        c.drawString(cols[1], y, desc)
        c.drawString(cols[2], y, f"{qty:g}")
        c.drawString(cols[3], y, f"{price:,.2f}")
        c.drawString(cols[4], y, f"{qty * price:,.2f}")
    c.line(40, y - 8, width - 40, y - 8)

    y -= 28
    for label, value in [("Subtotal", subtotal), ("GST @ 18%", tax), ("Total (INR)", total)]:
        c.setFont("Helvetica-Bold" if label.startswith("Total") else "Helvetica", 10)
        c.drawString(400, y, label)
        c.drawRightString(width - 40, y, f"{value:,.2f}")
        y -= 16

    y -= 30
    c.setFont("Helvetica-Bold", 10)
    c.drawString(40, y, "Payment Details")
    c.setFont("Helvetica", 10)
    c.drawString(40, y - 14, f"Bank: {bank_name}")
    c.drawString(40, y - 27, f"Account No: {bank_account}")
    c.drawString(40, y - 40, "Payment terms: 30 days from invoice date")
    c.setFont("Helvetica-Oblique", 8)
    c.drawString(40, 40, "This is a computer generated invoice. (Synthetic sample data)")
    c.save()
    return total


# Invoice cases ----------------------------------------------------------------------------

def build_cases(vendors: dict[str, Vendor]) -> list[dict]:
    """Return 50 invoice specs: 40 clean + 10 with a planted fraud pattern."""
    approved = [v for v in vendors.values() if v.name != UNAPPROVED_VENDOR]
    cases: list[dict] = []

    def base_case(vendor: Vendor, lines, po_number, fraud_type="", **overrides) -> dict:
        case = dict(vendor=vendor, vendor_name=vendor.name, address=vendor.address, tax_id=vendor.tax_id,
                    bank_account=vendor.bank_account, bank_name=vendor.bank_name,
                    number=vendor.new_invoice_number(), inv_date=TODAY - timedelta(days=RNG.randint(1, 25)),
                    po_number=po_number, lines=lines, fraud_type=fraud_type)
        case.update(overrides)
        return case

    def normal_po(vendor: Vendor, lines, received=None) -> str:
        return create_po(vendor, lines, TODAY - timedelta(days=RNG.randint(28, 40)), received)

    # 40 clean invoices
    for i in range(40):
        vendor = approved[i % len(approved)]
        lines = pick_lines(vendor)
        cases.append(base_case(vendor, lines, normal_po(vendor, lines)))

    v = vendors

    # 1. Exact duplicate of an already-paid invoice
    src = v["Sri Lakshmi Steels"].history[0]
    cases.append(base_case(v["Sri Lakshmi Steels"], src["lines"], src["po"], "duplicate",
                           number=src["number"], inv_date=src["date"]))

    # 2. Near-duplicate: same amount, invoice number with a suffix
    src = v["Kaveri Packaging Co"].history[1]
    cases.append(base_case(v["Kaveri Packaging Co"], src["lines"], src["po"], "near_duplicate",
                           number=src["number"] + "A", inv_date=TODAY - timedelta(days=3)))

    # 3. Bank account changed
    vendor = v["Coromandel Electricals"]
    lines = pick_lines(vendor)
    cases.append(base_case(vendor, lines, normal_po(vendor, lines), "bank_change",
                           bank_account=account_number(), bank_name="Yes Bank"))

    # 4. Overpriced vs PO
    vendor = v["Vellore Hardware Mart"]
    lines = pick_lines(vendor)
    po = normal_po(vendor, lines)
    desc, qty, price = lines[0]
    cases.append(base_case(vendor, [(desc, qty, money(price * 1.35))] + lines[1:], po, "overpriced"))

    # 5. Invoiced more than was received
    vendor = v["Chola Logistics"]
    desc, price = vendor.items[0]
    lines = [(desc, 30.0, price)]
    cases.append(base_case(vendor, lines, normal_po(vendor, lines, received=[22.0]), "over_quantity"))

    # 6. Vendor exists but is not approved
    vendor = v[UNAPPROVED_VENDOR]
    lines = pick_lines(vendor)
    cases.append(base_case(vendor, lines, normal_po(vendor, lines), "unapproved_vendor"))

    # 7. Unknown vendor, no PO
    ghost = Vendor(0, "Quick Trade Enterprises", "QTE", "Plot 9, Ring Road, Chennai, Tamil Nadu",
                   gstin(), account_number(), "Yes Bank",
                   [("Consulting Services", 4500.0), ("Miscellaneous Supplies", 3200.0)])
    lines = [("Consulting Services", 18.0, 4500.0), ("Miscellaneous Supplies", 12.0, 3200.0)]
    cases.append(base_case(ghost, lines, None, "unknown_vendor"))

    # 8. Total just under the approval limit (split / threshold avoidance)
    vendor = v["Pearl IT Solutions"]
    desc, price = max(vendor.items, key=lambda item: item[1])
    qty = float(int(415000 // price))
    lines = [(desc, qty, price)]
    cases.append(base_case(vendor, lines, normal_po(vendor, lines), "just_under_limit"))

    # 9. Tax ID does not match vendor master
    vendor = v["Bay Chemicals"]
    lines = pick_lines(vendor)
    cases.append(base_case(vendor, lines, normal_po(vendor, lines), "tax_id_mismatch", tax_id=gstin()))

    # 10. PO and invoice agree, but price is far above what this vendor normally charges
    vendor = v["Kongu Auto Parts"]
    lines = pick_lines(vendor, lambda: 1.4)
    cases.append(base_case(vendor, lines, normal_po(vendor, lines), "price_spike_vs_history"))

    RNG.shuffle(cases)
    return cases


def main() -> None:
    print(f"Resetting database at {settings.database_url.rsplit('@', 1)[-1]} ...")
    db.reset_schema()

    shutil.rmtree(settings.invoices_dir, ignore_errors=True)
    settings.invoices_dir.mkdir(parents=True, exist_ok=True)
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)

    accounts = create_demo_users()
    vendors = create_vendors()
    for vendor in vendors.values():
        create_history(vendor)
    cases = build_cases(vendors)

    with settings.labels_file.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["file", "is_fraud", "fraud_type", "invoice_number", "vendor_name", "total"])
        for i, case in enumerate(cases, 1):
            name = f"inv_{i:02d}.pdf"
            total = render_pdf(settings.invoices_dir / name, **{k: case[k] for k in (
                "vendor_name", "address", "tax_id", "bank_account", "bank_name",
                "number", "inv_date", "po_number", "lines")})
            writer.writerow([name, int(bool(case["fraud_type"])), case["fraud_type"],
                             case["number"], case["vendor_name"], f"{total:.2f}"])

    frauds = sum(1 for c in cases if c["fraud_type"])
    print(f"Created {len(vendors)} vendors, {len(cases)} invoice PDFs ({frauds} fraudulent).")
    print(f"PDFs:   {settings.invoices_dir}")
    print(f"Labels: {settings.labels_file}")
    print("\nSign-in accounts:")
    for role, email, password in accounts:
        print(f"  {role:<6} {email:<28} {password}")


def create_demo_users() -> list[tuple[str, str, str]]:
    """The admin from .env (or a default) plus a demo finance user."""
    admin = (settings.admin_email or "admin@invoiceguard.local", settings.admin_password or "Admin@12345")
    demo_user = ("user@invoiceguard.local", "User@12345")
    db.create_user(settings.admin_name, admin[0], hash_password(admin[1]), role="admin")
    db.create_user("Priya (AP Clerk)", demo_user[0], hash_password(demo_user[1]), role="user")
    return [("admin", *admin), ("user", *demo_user)]


if __name__ == "__main__":
    main()
