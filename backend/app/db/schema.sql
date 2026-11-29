-- Master data -------------------------------------------------------------

CREATE TABLE IF NOT EXISTS vendors (
    id            SERIAL PRIMARY KEY,
    name          TEXT UNIQUE NOT NULL,
    tax_id        TEXT NOT NULL,
    bank_account  TEXT NOT NULL,
    bank_name     TEXT NOT NULL,
    approved      BOOLEAN NOT NULL DEFAULT TRUE,
    created_at    DATE NOT NULL DEFAULT CURRENT_DATE
);

CREATE TABLE IF NOT EXISTS purchase_orders (
    id          SERIAL PRIMARY KEY,
    po_number   TEXT UNIQUE NOT NULL,
    vendor_id   INT NOT NULL REFERENCES vendors(id),
    order_date  DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS po_lines (
    id           SERIAL PRIMARY KEY,
    po_id        INT NOT NULL REFERENCES purchase_orders(id) ON DELETE CASCADE,
    description  TEXT NOT NULL,
    quantity     NUMERIC(12, 2) NOT NULL,
    unit_price   NUMERIC(12, 2) NOT NULL
);

CREATE TABLE IF NOT EXISTS goods_receipts (
    id                 SERIAL PRIMARY KEY,
    po_id              INT NOT NULL REFERENCES purchase_orders(id) ON DELETE CASCADE,
    description        TEXT NOT NULL,
    quantity_received  NUMERIC(12, 2) NOT NULL,
    received_date      DATE NOT NULL
);

-- Previously paid invoices (used for duplicate and price-history checks)
CREATE TABLE IF NOT EXISTS invoice_history (
    id              SERIAL PRIMARY KEY,
    vendor_id       INT NOT NULL REFERENCES vendors(id),
    invoice_number  TEXT NOT NULL,
    po_number       TEXT,
    invoice_date    DATE NOT NULL,
    total           NUMERIC(12, 2) NOT NULL
);

CREATE TABLE IF NOT EXISTS invoice_history_lines (
    id           SERIAL PRIMARY KEY,
    history_id   INT NOT NULL REFERENCES invoice_history(id) ON DELETE CASCADE,
    description  TEXT NOT NULL,
    quantity     NUMERIC(12, 2) NOT NULL,
    unit_price   NUMERIC(12, 2) NOT NULL
);

-- Invoices processed by the agents ----------------------------------------

CREATE TABLE IF NOT EXISTS invoices (
    id              SERIAL PRIMARY KEY,
    thread_id       TEXT UNIQUE NOT NULL,          -- LangGraph thread
    file_path       TEXT NOT NULL,
    original_name   TEXT NOT NULL,
    -- processing | approved | in_review | blocked | rejected | fraud_confirmed | needs_review | failed
    status          TEXT NOT NULL DEFAULT 'processing',
    invoice_number  TEXT,
    vendor_name     TEXT,
    vendor_id       INT REFERENCES vendors(id),
    po_number       TEXT,
    invoice_date    TEXT,
    total           NUMERIC(14, 2),
    extracted       JSONB,
    mismatches      JSONB,
    findings        JSONB,
    risk_score      INT,
    risk_band       TEXT,
    explanation     TEXT,
    decision_note   TEXT,
    error           TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_invoices_status ON invoices(status);

CREATE TABLE IF NOT EXISTS audit_log (
    id          BIGSERIAL PRIMARY KEY,
    invoice_id  INT NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
    step        TEXT NOT NULL,
    status      TEXT NOT NULL,          -- started | completed | failed | waiting
    detail      JSONB,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_audit_invoice ON audit_log(invoice_id, id);

-- Users and roles ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS users (
    id             SERIAL PRIMARY KEY,
    name           TEXT NOT NULL,
    email          TEXT UNIQUE NOT NULL,          -- stored lowercase
    password_hash  TEXT NOT NULL,
    role           TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('admin', 'user')),
    is_active      BOOLEAN NOT NULL DEFAULT TRUE,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_login_at  TIMESTAMPTZ
);

-- Who uploaded / decided each invoice (added in place so existing databases upgrade)
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS uploaded_by INT REFERENCES users(id) ON DELETE SET NULL;
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS decided_by  INT REFERENCES users(id) ON DELETE SET NULL;
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS decided_at  TIMESTAMPTZ;
