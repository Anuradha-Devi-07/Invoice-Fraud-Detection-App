"""Application settings, loaded from backend/.env."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")

# Only for local development; set JWT_SECRET in .env for anything shared.
DEV_JWT_SECRET = "dev-only-insecure-jwt-secret-change-me"


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str | None = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or None
    model: str = os.getenv("MODEL", "gemini-3.5-flash-lite")
    # Max Gemini requests per minute (free tier = 5). Set 0 on a paid plan to disable throttling.
    gemini_rpm: int = int(os.getenv("GEMINI_RPM", "5"))

    database_url: str = os.getenv(
        "DATABASE_URL", "postgresql://invoice:invoice@localhost:5432/invoice_fraud"
    )

    # Authentication
    jwt_secret: str = os.getenv("JWT_SECRET") or DEV_JWT_SECRET
    jwt_expire_hours: int = int(os.getenv("JWT_EXPIRE_HOURS", "8"))
    cookie_secure: bool = os.getenv("COOKIE_SECURE", "0").lower() in {"1", "true", "yes"}
    # First admin, created on startup when there are no users yet
    admin_email: str | None = os.getenv("ADMIN_EMAIL") or None
    admin_password: str | None = os.getenv("ADMIN_PASSWORD") or None
    admin_name: str = os.getenv("ADMIN_NAME", "Finance Admin")

    # Email alerts (default: local Mailpit test inbox from docker-compose, nothing leaves the PC)
    smtp_host: str | None = os.getenv("SMTP_HOST") or None
    smtp_port: int = int(os.getenv("SMTP_PORT", "1025"))
    smtp_user: str | None = os.getenv("SMTP_USER") or None
    smtp_password: str | None = os.getenv("SMTP_PASSWORD") or None
    smtp_starttls: bool = os.getenv("SMTP_STARTTLS", "0").lower() in {"1", "true", "yes"}
    mail_from: str = os.getenv("MAIL_FROM", "InvoiceGuard <alerts@invoiceguard.local>")
    alert_on_review: bool = os.getenv("ALERT_ON_REVIEW", "0").lower() in {"1", "true", "yes"}
    # Base URL of the website, used for "Open invoice" links in emails
    app_url: str = os.getenv("APP_URL", "http://localhost:5173").rstrip("/")
    # Time zone for times shown in reports and emails
    timezone: str = os.getenv("APP_TIMEZONE", "Asia/Kolkata")

    data_dir: Path = BACKEND_DIR / "data"
    invoices_dir: Path = field(default=BACKEND_DIR / "data" / "invoices")
    uploads_dir: Path = field(default=BACKEND_DIR / "data" / "uploads")
    labels_file: Path = field(default=BACKEND_DIR / "data" / "labels.csv")

    # Validator: allowed unit-price difference between invoice and PO
    price_tolerance: float = float(os.getenv("PRICE_TOLERANCE", "0.02"))
    # Fraud rules
    price_history_threshold: float = float(os.getenv("PRICE_HISTORY_THRESHOLD", "0.20"))
    approval_limit: float = float(os.getenv("APPROVAL_LIMIT", "500000"))
    just_under_pct: float = 0.05
    duplicate_fuzzy_ratio: float = 90.0
    duplicate_window_days: int = 30
    new_vendor_days: int = 30

    # Approver bands (risk score 0-100)
    auto_approve_max: int = 30
    review_max: int = 70


settings = Settings()
