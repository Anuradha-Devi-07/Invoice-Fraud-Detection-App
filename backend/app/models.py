"""Pydantic models shared by the agents and the API."""

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Severity = Literal["low", "medium", "high", "critical"]


class LineItem(BaseModel):
    description: str
    quantity: float
    unit_price: float
    amount: float


class ExtractedInvoice(BaseModel):
    """What the Extractor agent reads from an invoice document."""

    invoice_number: str
    vendor_name: str
    vendor_tax_id: str | None = Field(description="GSTIN / tax ID printed for the vendor")
    invoice_date: str | None = Field(description="YYYY-MM-DD")
    po_number: str | None = Field(description="Purchase order number referenced on the invoice")
    currency: str | None
    line_items: list[LineItem]
    subtotal: float | None
    tax: float | None
    total: float
    bank_account: str | None = Field(description="Vendor bank account number for payment")
    bank_name: str | None


class LLMFinding(BaseModel):
    code: str = Field(description="Short UPPER_SNAKE_CASE code, e.g. ROUND_AMOUNT")
    severity: Literal["low", "medium", "high"]
    message: str


class LLMReview(BaseModel):
    findings: list[LLMFinding]


class RiskExplanation(BaseModel):
    explanation: str


_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
Role = Literal["admin", "user"]


def _clean_email(value: str) -> str:
    value = value.strip().lower()
    if not _EMAIL_RE.match(value) or len(value) > 254:
        raise ValueError("Enter a valid email address.")
    return value


class LoginIn(BaseModel):
    email: str
    password: str

    _email = field_validator("email")(_clean_email)


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str
    password: str = Field(min_length=8, max_length=128)

    _email = field_validator("email")(_clean_email)

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Name must be at least 2 characters.")
        return value


class UserCreateIn(RegisterIn):
    role: Role = "user"


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class UserUpdateIn(BaseModel):
    role: Role | None = None
    is_active: bool | None = None


class Resolution(BaseModel):
    """Admin action on a blocked invoice."""

    action: Literal["release", "confirm_fraud"]
    note: str | None = Field(default=None, max_length=1000)

    @field_validator("note")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        value = (value or "").strip()
        return value or None

    @model_validator(mode="after")
    def _release_needs_reason(self) -> "Resolution":
        if self.action == "release" and (not self.note or len(self.note) < 10):
            raise ValueError("Releasing a blocked payment needs a reason of at least 10 characters.")
        return self


class Decision(BaseModel):
    action: Literal["approve", "reject"]
    note: str | None = None


def finding(code: str, severity: Severity, message: str, source: str) -> dict:
    """A finding as stored in graph state and the database."""
    return {"code": code, "severity": severity, "message": message, "source": source}
