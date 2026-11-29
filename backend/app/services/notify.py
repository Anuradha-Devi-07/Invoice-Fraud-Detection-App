"""Email alerts to finance admins (SMTP, stdlib only)."""

import html
import logging
import smtplib
from email.message import EmailMessage

from ..config import settings

log = logging.getLogger("notify")

SEVERITY_COLORS = {"critical": "#d03b3b", "high": "#c2410c", "medium": "#b45309", "low": "#475569"}


class EmailError(RuntimeError):
    """Email could not be sent."""


def send_email(to: list[str], subject: str, text: str, html_body: str) -> None:
    if not settings.smtp_host:
        raise EmailError("SMTP_HOST is not set, so email alerts are off")
    if not to:
        raise EmailError("no active admin email addresses to send to")
    msg = EmailMessage()
    msg["From"] = settings.mail_from
    msg["To"] = ", ".join(to)
    msg["Subject"] = subject
    msg.set_content(text)
    msg.add_alternative(html_body, subtype="html")
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
            if settings.smtp_starttls:
                smtp.starttls()
            if settings.smtp_user and settings.smtp_password:
                smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(msg)
    except (OSError, smtplib.SMTPException) as e:
        raise EmailError(f"could not send email via {settings.smtp_host}:{settings.smtp_port}: {e}") from e


def _money(value) -> str:
    return f"INR {value:,.2f}" if isinstance(value, (int, float)) else "-"


def invoice_alert(kind: str, invoice_id: int, invoice: dict, risk: dict, findings: list[dict]) -> tuple[str, str, str]:
    """Build (subject, text, html) for a 'blocked' or 'review' alert."""
    number = invoice.get("invoice_number") or f"#{invoice_id}"
    vendor = invoice.get("vendor_name") or "Unknown vendor"
    link = f"{settings.app_url}/invoices/{invoice_id}"
    if kind == "blocked":
        subject = f"⛔ Invoice blocked: {number} from {vendor}"
        headline = "InvoiceGuard blocked an invoice before payment."
        accent = "#d03b3b"
    else:
        subject = f"⏸ Invoice needs review: {number} from {vendor}"
        headline = "An invoice is waiting for a finance admin to approve or reject it."
        accent = "#b45309"

    top = sorted(findings, key=lambda f: ["critical", "high", "medium", "low"].index(f.get("severity", "low")))[:5]
    facts = [
        ("Vendor", vendor),
        ("Invoice", number),
        ("Amount", _money(invoice.get("total"))),
        ("Risk score", f"{risk.get('score', '-')} / 100 ({str(risk.get('band', '')).title()})"),
    ]

    text_lines = [headline, ""] + [f"{k}: {v}" for k, v in facts] + ["", "Why:", risk.get("explanation") or "-", ""]
    text_lines += [f"- [{f['severity'].upper()}] {f['message']}" for f in top]
    text_lines += ["", f"Open invoice: {link}", "", "Sent by InvoiceGuard"]

    e = html.escape
    rows = "".join(
        f'<tr><td style="padding:4px 12px 4px 0;color:#64748b">{e(k)}</td>'
        f'<td style="padding:4px 0;font-weight:600;color:#0f172a">{e(str(v))}</td></tr>'
        for k, v in facts
    )
    items = "".join(
        f'<li style="margin:6px 0"><span style="color:{SEVERITY_COLORS.get(f["severity"], "#475569")};'
        f'font-weight:700;text-transform:uppercase;font-size:11px">{e(f["severity"])}</span> '
        f'{e(f["message"])}</li>'
        for f in top
    )
    html_body = f"""\
<div style="font-family:Segoe UI,Arial,sans-serif;max-width:560px;margin:0 auto;color:#0f172a">
  <div style="background:#0b1f3f;color:#fff;padding:16px 20px;border-radius:10px 10px 0 0">
    <strong style="font-size:16px">Invoice</strong><span style="font-size:16px;font-weight:300">Guard</span>
  </div>
  <div style="border:1px solid #e2e8f0;border-top:4px solid {accent};padding:20px;border-radius:0 0 10px 10px">
    <p style="margin:0 0 14px;font-size:15px;font-weight:600">{e(headline)}</p>
    <table style="border-collapse:collapse;font-size:14px">{rows}</table>
    <p style="margin:16px 0 6px;font-weight:600">Why</p>
    <p style="margin:0;font-size:14px;line-height:1.5;color:#334155">{e(risk.get("explanation") or "-")}</p>
    {f'<ul style="padding-left:18px;font-size:14px;color:#334155">{items}</ul>' if items else ""}
    <a href="{e(link)}" style="display:inline-block;margin-top:14px;background:#256abf;color:#fff;text-decoration:none;
       padding:10px 16px;border-radius:6px;font-weight:600;font-size:14px">Open invoice</a>
  </div>
  <p style="font-size:12px;color:#94a3b8;margin-top:12px">You receive this because you are an InvoiceGuard admin.</p>
</div>"""
    return subject, "\n".join(text_lines), html_body


def alert_admins(kind: str, invoice_id: int, invoice: dict, risk: dict, findings: list[dict], recipients: list[str]) -> dict:
    """Send an alert; never raises. Returns a small summary for the audit log."""
    subject, text, html_body = invoice_alert(kind, invoice_id, invoice, risk, findings)
    try:
        send_email(recipients, subject, text, html_body)
    except EmailError as e:
        log.warning("Email alert for invoice %s not sent: %s", invoice_id, e)
        return {"kind": kind, "sent": False, "error": str(e)}
    log.info("Email alert for invoice %s sent to %d admin(s)", invoice_id, len(recipients))
    return {"kind": kind, "sent": True, "recipients": len(recipients)}
