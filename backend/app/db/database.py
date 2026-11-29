"""PostgreSQL access: connection pool and query helpers."""

import uuid
from pathlib import Path
from typing import Any

from psycopg.errors import UniqueViolation
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg.types.numeric import FloatLoader
from psycopg_pool import ConnectionPool

from ..config import settings

SCHEMA_FILE = Path(__file__).with_name("schema.sql")
APP_TABLES = [
    "audit_log",
    "invoices",
    "users",
    "invoice_history_lines",
    "invoice_history",
    "goods_receipts",
    "po_lines",
    "purchase_orders",
    "vendors",
]
INVOICE_COLUMNS = {
    "status", "invoice_number", "vendor_name", "vendor_id", "po_number", "invoice_date",
    "total", "extracted", "mismatches", "findings", "risk_score", "risk_band",
    "explanation", "decision_note", "error", "decided_by", "decided_at",
}
SUMMARY_COLUMNS = (
    "i.id, i.original_name, i.status, i.invoice_number, i.vendor_name, i.po_number, i.invoice_date, "
    "i.total, i.risk_score, i.risk_band, i.created_at, i.updated_at, "
    "u.name AS uploaded_by_name"
)
USER_COLUMNS = "id, name, email, role, is_active, created_at, last_login_at"

_pool: ConnectionPool | None = None


def _configure(conn) -> None:
    # Return NUMERIC as float so values are JSON/graph-state friendly.
    conn.adapters.register_loader("numeric", FloatLoader)


def get_pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        _pool = ConnectionPool(
            settings.database_url,
            min_size=1,
            max_size=10,
            kwargs={"autocommit": True, "row_factory": dict_row},
            configure=_configure,
            open=True,
        )
    return _pool


def _adapt(value: Any) -> Any:
    return Jsonb(value) if isinstance(value, (dict, list)) else value


def fetch_all(sql: str, params: tuple | list | None = None) -> list[dict]:
    with get_pool().connection() as conn:
        return conn.execute(sql, params).fetchall()


def fetch_one(sql: str, params: tuple | list | None = None) -> dict | None:
    with get_pool().connection() as conn:
        return conn.execute(sql, params).fetchone()


def execute(sql: str, params: tuple | list | None = None) -> None:
    with get_pool().connection() as conn:
        conn.execute(sql, params)


# Schema ---------------------------------------------------------------------

def init_schema() -> None:
    with get_pool().connection() as conn:
        conn.execute(SCHEMA_FILE.read_text(encoding="utf-8"))


def reset_schema() -> None:
    with get_pool().connection() as conn:
        conn.execute(f"DROP TABLE IF EXISTS {', '.join(APP_TABLES)} CASCADE")
        conn.execute(SCHEMA_FILE.read_text(encoding="utf-8"))


# Invoices -------------------------------------------------------------------

def create_invoice(file_path: str, original_name: str, uploaded_by: int | None = None) -> int:
    row = fetch_one(
        "INSERT INTO invoices (thread_id, file_path, original_name, uploaded_by) "
        "VALUES (%s, %s, %s, %s) RETURNING id",
        (str(uuid.uuid4()), file_path, original_name, uploaded_by),
    )
    return row["id"]


def update_invoice(invoice_id: int, **fields: Any) -> None:
    unknown = set(fields) - INVOICE_COLUMNS
    if unknown:
        raise ValueError(f"Unknown invoice columns: {unknown}")
    if not fields:
        return
    sets = ", ".join(f"{name} = %s" for name in fields)
    params = [_adapt(v) for v in fields.values()] + [invoice_id]
    execute(f"UPDATE invoices SET {sets}, updated_at = now() WHERE id = %s", params)


def get_invoice(invoice_id: int) -> dict | None:
    return fetch_one("SELECT * FROM invoices WHERE id = %s", (invoice_id,))


def get_invoice_detail(invoice_id: int) -> dict | None:
    """Invoice row plus the names of who uploaded and who decided it."""
    return fetch_one(
        """
        SELECT i.*, up.name AS uploaded_by_name, dec.name AS decided_by_name
          FROM invoices i
          LEFT JOIN users up ON up.id = i.uploaded_by
          LEFT JOIN users dec ON dec.id = i.decided_by
         WHERE i.id = %s
        """,
        (invoice_id,),
    )


def invoice_exists_for_file(file_path: str) -> bool:
    return fetch_one("SELECT 1 FROM invoices WHERE file_path = %s", (file_path,)) is not None


def list_invoices(status: str | None = None, risk_band: str | None = None) -> list[dict]:
    where, params = [], []
    if status:
        where.append("i.status = %s")
        params.append(status)
    if risk_band:
        where.append("i.risk_band = %s")
        params.append(risk_band)
    clause = f"WHERE {' AND '.join(where)}" if where else ""
    return fetch_all(
        f"SELECT {SUMMARY_COLUMNS} FROM invoices i LEFT JOIN users u ON u.id = i.uploaded_by "
        f"{clause} ORDER BY i.id DESC",
        params,
    )


def delete_all_invoices() -> None:
    execute("DELETE FROM invoices")


# Users ------------------------------------------------------------------------

class DuplicateEmail(Exception):
    """An account with this email already exists."""


def create_user(name: str, email: str, password_hash: str, role: str = "user") -> dict:
    try:
        return fetch_one(
            f"INSERT INTO users (name, email, password_hash, role) VALUES (%s, %s, %s, %s) RETURNING {USER_COLUMNS}",
            (name, email.lower(), password_hash, role),
        )
    except UniqueViolation as e:
        raise DuplicateEmail(email) from e


def get_user(user_id: int) -> dict | None:
    return fetch_one(f"SELECT {USER_COLUMNS} FROM users WHERE id = %s", (user_id,))


def get_user_by_email(email: str) -> dict | None:
    """Includes password_hash - only for login."""
    return fetch_one(f"SELECT {USER_COLUMNS}, password_hash FROM users WHERE email = %s", (email.lower(),))


def list_users() -> list[dict]:
    return fetch_all(f"SELECT {USER_COLUMNS} FROM users ORDER BY created_at")


def update_user(user_id: int, **fields: Any) -> dict | None:
    allowed = {"role", "is_active", "name"}
    unknown = set(fields) - allowed
    if unknown:
        raise ValueError(f"Unknown user columns: {unknown}")
    if not fields:
        return get_user(user_id)
    sets = ", ".join(f"{name} = %s" for name in fields)
    return fetch_one(
        f"UPDATE users SET {sets} WHERE id = %s RETURNING {USER_COLUMNS}",
        [*fields.values(), user_id],
    )


def count_users() -> int:
    return fetch_one("SELECT count(*)::int AS n FROM users")["n"]


def list_admin_emails() -> list[str]:
    return [r["email"] for r in fetch_all("SELECT email FROM users WHERE role = 'admin' AND is_active ORDER BY id")]


def set_password(user_id: int, password_hash: str) -> None:
    execute("UPDATE users SET password_hash = %s WHERE id = %s", (password_hash, user_id))


def count_active_admins() -> int:
    return fetch_one("SELECT count(*)::int AS n FROM users WHERE role = 'admin' AND is_active")["n"]


def touch_last_login(user_id: int) -> None:
    execute("UPDATE users SET last_login_at = now() WHERE id = %s", (user_id,))


# Audit log --------------------------------------------------------------------

def add_audit(invoice_id: int, step: str, status: str, detail: dict | None = None) -> None:
    execute(
        "INSERT INTO audit_log (invoice_id, step, status, detail) VALUES (%s, %s, %s, %s)",
        (invoice_id, step, status, Jsonb(detail or {})),
    )


def get_audit(invoice_id: int, after_id: int = 0) -> list[dict]:
    return fetch_all(
        "SELECT id, step, status, detail, created_at FROM audit_log "
        "WHERE invoice_id = %s AND id > %s ORDER BY id",
        (invoice_id, after_id),
    )


# Lookups used by the agents ------------------------------------------------------

def get_vendors() -> list[dict]:
    return fetch_all(
        "SELECT id, name, tax_id, bank_account, bank_name, approved, created_at::text AS created_at "
        "FROM vendors ORDER BY id"
    )


def get_po(po_number: str) -> dict | None:
    po = fetch_one(
        "SELECT id, po_number, vendor_id, order_date::text AS order_date "
        "FROM purchase_orders WHERE upper(po_number) = upper(%s)",
        (po_number.strip(),),
    )
    if po is None:
        return None
    po["lines"] = fetch_all(
        "SELECT description, quantity, unit_price FROM po_lines WHERE po_id = %s ORDER BY id",
        (po["id"],),
    )
    po["receipts"] = fetch_all(
        "SELECT description, quantity_received FROM goods_receipts WHERE po_id = %s ORDER BY id",
        (po["id"],),
    )
    return po


def get_prior_invoices(vendor_id: int | None, vendor_name: str, exclude_invoice_id: int) -> list[dict]:
    """Paid history + other processed invoices for the same vendor."""
    return fetch_all(
        """
        SELECT invoice_number, total, invoice_date::text AS invoice_date, 'history' AS source
          FROM invoice_history WHERE vendor_id = %s
        UNION ALL
        SELECT invoice_number, total, invoice_date, 'processed' AS source
          FROM invoices
         WHERE id <> %s AND invoice_number IS NOT NULL AND status <> 'failed'
           AND (vendor_id = %s OR lower(vendor_name) = lower(%s))
        """,
        (vendor_id, exclude_invoice_id, vendor_id, vendor_name),
    )


def get_average_prices(vendor_id: int) -> dict[str, float]:
    rows = fetch_all(
        """
        SELECT l.description, avg(l.unit_price)::float8 AS avg_price
          FROM invoice_history_lines l
          JOIN invoice_history h ON h.id = l.history_id
         WHERE h.vendor_id = %s
         GROUP BY l.description
        """,
        (vendor_id,),
    )
    return {r["description"]: r["avg_price"] for r in rows}


# Dashboard stats ---------------------------------------------------------------

def get_stats() -> dict:
    by_status = fetch_all(
        "SELECT status, count(*)::int AS count, coalesce(sum(total), 0)::float8 AS amount "
        "FROM invoices GROUP BY status"
    )
    buckets = fetch_one(
        """
        SELECT count(*) FILTER (WHERE risk_score <= %s)::int AS low,
               count(*) FILTER (WHERE risk_score > %s AND risk_score <= %s)::int AS medium,
               count(*) FILTER (WHERE risk_score > %s)::int AS high
          FROM invoices WHERE risk_score IS NOT NULL
        """,
        (settings.auto_approve_max, settings.auto_approve_max, settings.review_max, settings.review_max),
    )
    top_findings = fetch_all(
        """
        SELECT f->>'code' AS code, count(*)::int AS count
          FROM invoices, jsonb_array_elements(coalesce(findings, '[]'::jsonb) || coalesce(mismatches, '[]'::jsonb)) f
         GROUP BY 1 ORDER BY 2 DESC LIMIT 8
        """
    )
    counts = {r["status"]: r["count"] for r in by_status}
    amounts = {r["status"]: r["amount"] for r in by_status}
    flagged = ("in_review", "blocked", "rejected", "fraud_confirmed", "needs_review")
    return {
        "total": sum(counts.values()),
        "by_status": counts,
        "total_amount": sum(amounts.values()),
        "flagged_amount": sum(amounts.get(s, 0.0) for s in flagged),
        "blocked_amount": sum(amounts.get(s, 0.0) for s in ("blocked", "rejected", "fraud_confirmed")),
        "risk_buckets": buckets,
        "top_findings": top_findings,
    }
