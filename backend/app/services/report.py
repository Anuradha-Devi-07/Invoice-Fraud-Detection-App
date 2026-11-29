"""PDF risk report for a single invoice (reportlab)."""

from datetime import datetime, timezone
from io import BytesIO
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from ..config import settings

NAVY = colors.HexColor("#0b1f3f")
BRAND = colors.HexColor("#256abf")
INK = colors.HexColor("#0f172a")
MUTED = colors.HexColor("#64748b")
LINE = colors.HexColor("#e2e8f0")
SOFT = colors.HexColor("#f8fafc")

BAND_COLORS = {"low": colors.HexColor("#10b981"), "medium": colors.HexColor("#f59e0b"), "high": colors.HexColor("#ef4444")}
SEVERITY_COLORS = {
    "critical": colors.HexColor("#d03b3b"), "high": colors.HexColor("#c2410c"),
    "medium": colors.HexColor("#b45309"), "low": colors.HexColor("#475569"),
}
STATUS_LABELS = {
    "approved": "Approved", "in_review": "In review", "needs_review": "Needs attention", "blocked": "Blocked",
    "rejected": "Rejected", "fraud_confirmed": "Fraud confirmed", "processing": "Processing", "failed": "Failed",
}
STEP_LABELS = {
    "extract": "Extractor", "validate": "Validator", "detect_fraud": "Fraud Detector", "score_risk": "Risk Scorer",
    "auto_approve": "Approver: auto-approved", "human_review": "Approver: human review",
    "block_and_alert": "Approver: blocked", "needs_review": "Approver: needs attention", "email_alert": "Email alert",
    "admin_override": "Admin decision on blocked invoice",
}
SEVERITY_ORDER = ["critical", "high", "medium", "low"]

_base = getSampleStyleSheet()["Normal"]
BODY = ParagraphStyle("body", parent=_base, fontName="Helvetica", fontSize=9.5, leading=13, textColor=INK)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=8.5, leading=11, textColor=MUTED)
H2 = ParagraphStyle("h2", parent=BODY, fontName="Helvetica-Bold", fontSize=11.5, leading=14, spaceBefore=8, spaceAfter=4)
CELL = ParagraphStyle("cell", parent=BODY, fontSize=9, leading=12)
CELL_B = ParagraphStyle("cellb", parent=CELL, fontName="Helvetica-Bold")


def _p(text, style=CELL) -> Paragraph:
    return Paragraph(escape("" if text is None else str(text)), style)


def _money(value) -> str:
    return f"INR {value:,.2f}" if isinstance(value, (int, float)) else "-"


def _when(value) -> str:
    if value is None:
        return "-"
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return value
    if value.tzinfo:
        value = value.astimezone(ZoneInfo(settings.timezone))
    return value.strftime("%d %b %Y, %I:%M %p")


def _table(rows, widths, header=True, extra=()) -> Table:
    t = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), SOFT), ("LINEBELOW", (0, 0), (-1, 0), 0.8, MUTED)]
    t.setStyle(TableStyle(style + list(extra)))
    return t


def build_invoice_report(inv: dict, audit: list[dict], generated_by: str) -> bytes:
    """Return the PDF bytes for one invoice (a row from db.get_invoice_detail)."""
    buf = BytesIO()
    extracted = inv.get("extracted") or {}
    findings = sorted(
        (inv.get("mismatches") or []) + (inv.get("findings") or []),
        key=lambda f: SEVERITY_ORDER.index(f.get("severity", "low")) if f.get("severity") in SEVERITY_ORDER else 9,
    )
    number = inv.get("invoice_number") or inv.get("original_name") or f"#{inv.get('id')}"
    width = A4[0] - 36 * mm
    generated = datetime.now(timezone.utc)

    def header_footer(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(NAVY)
        canvas.rect(0, A4[1] - 22 * mm, A4[0], 22 * mm, stroke=0, fill=1)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 15)
        canvas.drawString(18 * mm, A4[1] - 13.5 * mm, "Invoice")
        canvas.setFont("Helvetica", 15)
        canvas.drawString(18 * mm + canvas.stringWidth("Invoice", "Helvetica-Bold", 15), A4[1] - 13.5 * mm, "Guard")
        canvas.setFont("Helvetica", 9)
        canvas.drawRightString(A4[0] - 18 * mm, A4[1] - 12 * mm, "Invoice Risk Report")
        canvas.drawRightString(A4[0] - 18 * mm, A4[1] - 16.5 * mm, f"Invoice {number}")
        canvas.setFillColor(MUTED)
        canvas.setFont("Helvetica", 7.5)
        canvas.drawString(18 * mm, 10 * mm, f"Generated {_when(generated)} by {generated_by} · Confidential")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=28 * mm, bottomMargin=16 * mm,
        title=f"InvoiceGuard report {number}", author="InvoiceGuard",
    )
    story = []

    # Status / risk banner
    band = inv.get("risk_band")
    score = inv.get("risk_score")
    status = STATUS_LABELS.get(inv.get("status"), inv.get("status") or "-")
    banner = _table(
        [[_p("STATUS", SMALL), _p("RISK SCORE", SMALL), _p("AMOUNT", SMALL)],
         [_p(status, ParagraphStyle("s", parent=CELL_B, fontSize=13, leading=16)),
          _p(f"{score if score is not None else '-'} / 100  {(band or '').title()}",
             ParagraphStyle("r", parent=CELL_B, fontSize=13, leading=16, textColor=BAND_COLORS.get(band, INK))),
          _p(_money(inv.get("total")), ParagraphStyle("a", parent=CELL_B, fontSize=13, leading=16))]],
        [width / 3] * 3, header=False,
        extra=[("BACKGROUND", (0, 0), (-1, -1), SOFT), ("BOX", (0, 0), (-1, -1), 0.6, LINE),
               ("LINEBELOW", (0, 0), (-1, -1), 0, colors.white),
               ("LINEBEFORE", (0, 0), (0, -1), 3, BAND_COLORS.get(band, MUTED))],
    )
    story += [banner, Spacer(1, 6)]

    # Summary
    story.append(Paragraph("Invoice summary", H2))
    decided = inv.get("decided_by_name")
    pairs = [
        ("Vendor", inv.get("vendor_name")), ("Invoice number", number),
        ("Invoice date", inv.get("invoice_date")), ("PO number", inv.get("po_number")),
        ("Vendor GSTIN", extracted.get("vendor_tax_id")), ("Bank / account", " ".join(
            x for x in (extracted.get("bank_name"), extracted.get("bank_account")) if x) or None),
        ("Uploaded by", inv.get("uploaded_by_name") or "System (batch)"), ("Received", _when(inv.get("created_at"))),
        ("Decided by", f"{decided}, {_when(inv.get('decided_at'))}" if decided else
         ("Pending" if inv.get("status") == "in_review" else "Automatic")),
        ("Source file", inv.get("original_name")),
    ]
    rows = []
    for i in range(0, len(pairs), 2):
        (k1, v1), (k2, v2) = pairs[i], pairs[i + 1]
        rows.append([_p(k1, SMALL), _p(v1 or "-", CELL_B), _p(k2, SMALL), _p(v2 or "-", CELL_B)])
    story.append(_table(rows, [width * 0.17, width * 0.33, width * 0.17, width * 0.33], header=False))

    # Assessment
    story.append(Paragraph("Risk assessment", H2))
    story.append(_p(inv.get("explanation") or "No assessment available.", BODY))
    if inv.get("decision_note"):
        story += [Spacer(1, 4), Paragraph(f"<b>Reviewer note:</b> {escape(inv['decision_note'])}", BODY)]
    if inv.get("error"):
        story += [Spacer(1, 4), Paragraph(f"<b>Processing error:</b> {escape(inv['error'])}", BODY)]

    # Findings
    story.append(Paragraph(f"Findings ({len(findings)})", H2))
    if findings:
        src = {"validator": "3-way match", "rules": "Fraud rule", "llm": "AI review"}
        rows = [[_p("Severity", CELL_B), _p("Finding", CELL_B), _p("Source", CELL_B)]]
        extra = []
        for i, f in enumerate(findings, 1):
            sev = f.get("severity", "low")
            rows.append([
                _p(sev.upper(), ParagraphStyle(f"sev{i}", parent=CELL_B, fontSize=8, textColor=SEVERITY_COLORS.get(sev, MUTED))),
                Paragraph(f"<b>{escape(f.get('code', '').replace('_', ' ').title())}</b><br/>{escape(f.get('message', ''))}", CELL),
                _p(src.get(f.get("source"), f.get("source")), SMALL),
            ])
        story.append(_table(rows, [width * 0.13, width * 0.67, width * 0.2], extra=extra))
    else:
        story.append(_p("No issues found. The invoice matches its purchase order, goods receipt and vendor record.", BODY))

    # Line items
    items = extracted.get("line_items") or []
    if items:
        story.append(Paragraph("Line items", H2))
        rows = [[_p("Description", CELL_B), _p("Qty", CELL_B), _p("Unit price", CELL_B), _p("Amount", CELL_B)]]
        rows += [[_p(li.get("description")), _p(f"{li.get('quantity', 0):g}"), _p(_money(li.get("unit_price"))),
                  _p(_money(li.get("amount")))] for li in items]
        for label, value in (("Subtotal", extracted.get("subtotal")), ("Tax", extracted.get("tax")), ("Total", extracted.get("total"))):
            rows.append(["", "", _p(label, CELL_B), _p(_money(value), CELL_B)])
        story.append(_table(rows, [width * 0.46, width * 0.1, width * 0.22, width * 0.22],
                            extra=[("ALIGN", (1, 0), (-1, -1), "RIGHT")]))

    # Agent pipeline
    steps = [a for a in audit if a.get("status") in ("completed", "failed", "waiting")]
    if steps:
        story.append(Paragraph("Agent pipeline and audit trail", H2))
        rows = [[_p("Time", CELL_B), _p("Step", CELL_B), _p("Result", CELL_B)]]
        rows += [[_p(_when(a.get("created_at")), SMALL), _p(STEP_LABELS.get(a["step"], a["step"])),
                  _p(a["status"].title())] for a in steps]
        story.append(_table(rows, [width * 0.3, width * 0.45, width * 0.25]))

    doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
    return buf.getvalue()
