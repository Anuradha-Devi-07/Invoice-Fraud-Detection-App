from dataclasses import replace

import pytest

from app.config import settings
from app.services import notify

INVOICE = {"invoice_number": "MPH-1101", "vendor_name": "Marina Print House", "total": 65560.8}
RISK = {"score": 80, "band": "high", "explanation": "This invoice was already paid. <script>x</script>"}
FINDINGS = [
    {"code": "TOTAL_MISMATCH", "severity": "medium", "message": "Totals differ.", "source": "validator"},
    {"code": "DUPLICATE_INVOICE", "severity": "critical", "message": "Already received.", "source": "rules"},
]


class FakeSMTP:
    sent: list = []

    def __init__(self, host, port, timeout):
        self.host, self.port = host, port
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self):
        self.calls.append("starttls")

    def login(self, user, password):
        self.calls.append(("login", user))

    def send_message(self, msg):
        FakeSMTP.sent.append((self.host, self.port, msg, list(self.calls)))


@pytest.fixture
def smtp(monkeypatch):
    FakeSMTP.sent = []
    monkeypatch.setattr(notify.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(notify, "settings", replace(settings, smtp_host="mail.test", smtp_port=2525,
                                                    smtp_user=None, smtp_password=None, smtp_starttls=False))
    return FakeSMTP


def test_blocked_alert_content():
    subject, text, html = notify.invoice_alert("blocked", 7, INVOICE, RISK, FINDINGS)
    assert "blocked" in subject.lower() and "MPH-1101" in subject and "Marina Print House" in subject
    assert "INR 65,560.80" in text and "80 / 100 (High)" in text
    assert text.index("Already received.") < text.index("Totals differ.")  # most severe first
    assert "/invoices/7" in text and "/invoices/7" in html
    assert "<script>" not in html  # explanation is escaped


def test_review_alert_subject():
    subject, _, _ = notify.invoice_alert("review", 7, INVOICE, RISK, FINDINGS)
    assert "needs review" in subject.lower()


def test_alert_is_sent_to_admins(smtp):
    result = notify.alert_admins("blocked", 7, INVOICE, RISK, FINDINGS, ["a@x.com", "b@x.com"])
    assert result == {"kind": "blocked", "sent": True, "recipients": 2}
    host, port, msg, calls = smtp.sent[0]
    assert (host, port) == ("mail.test", 2525)
    assert msg["To"] == "a@x.com, b@x.com"
    assert msg.get_content_type() == "multipart/alternative"
    assert calls == []  # no TLS/login for the local test inbox


def test_starttls_and_login_when_configured(smtp, monkeypatch):
    monkeypatch.setattr(notify, "settings", replace(notify.settings, smtp_starttls=True, smtp_user="me", smtp_password="pw"))
    notify.alert_admins("blocked", 7, INVOICE, RISK, FINDINGS, ["a@x.com"])
    assert smtp.sent[0][3] == ["starttls", ("login", "me")]


def test_no_recipients_is_reported_not_raised(smtp):
    result = notify.alert_admins("blocked", 7, INVOICE, RISK, FINDINGS, [])
    assert result["sent"] is False and "admin" in result["error"]


def test_email_off_when_smtp_not_configured(monkeypatch):
    monkeypatch.setattr(notify, "settings", replace(settings, smtp_host=None))
    result = notify.alert_admins("blocked", 7, INVOICE, RISK, FINDINGS, ["a@x.com"])
    assert result["sent"] is False and "SMTP_HOST" in result["error"]


def test_unreachable_server_is_reported_not_raised(monkeypatch):
    def boom(*a, **k):
        raise ConnectionRefusedError("refused")

    monkeypatch.setattr(notify.smtplib, "SMTP", boom)
    monkeypatch.setattr(notify, "settings", replace(settings, smtp_host="mail.test"))
    result = notify.alert_admins("blocked", 7, INVOICE, RISK, FINDINGS, ["a@x.com"])
    assert result["sent"] is False and "refused" in result["error"]
