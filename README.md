# Invoice Guard: Multi-Agent Invoice Fraud Detection

Five AI agents, orchestrated with **LangGraph**, read supplier invoices, match them against purchase
orders and goods receipts, look for fraud, score the risk, and approve, block, or pause each
invoice for a human reviewer.

| Layer | Tech |
|---|---|
| Frontend | React 18, Vite, TypeScript, Tailwind CSS, TanStack Query, Recharts |
| Backend | FastAPI, Uvicorn, Server-Sent Events |
| Agents | LangGraph (`StateGraph`, `interrupt()`, `PostgresSaver` checkpointer) |
| LLM | Google Gemini via the `google-genai` SDK (PDF/image input, structured Pydantic output) |
| Database | PostgreSQL 16 (Docker), psycopg 3 |
| Tools | rapidfuzz (fuzzy matching), reportlab (sample PDFs), pytest |

## How it works

```
                 ┌─────────────┐
 Invoice PDF ──▶ │  Extractor  │  Gemini reads the PDF/image -> structured JSON (retries up to 3x)
                 └──────┬──────┘
                        ▼
                 ┌─────────────┐
                 │  Validator  │  3-way match: invoice vs purchase order vs goods receipt
                 └──────┬──────┘
                        ▼
                 ┌─────────────┐  rules: duplicates, bank account change, tax ID, unknown /
                 │   Fraud     │  unapproved vendor, price vs history, just under approval limit
                 │  Detector   │  + Gemini review for anything the rules miss
                 └──────┬──────┘
                        ▼
                 ┌─────────────┐
                 │ Risk Scorer │  severity weights -> 0-100 score + plain-English explanation
                 └──────┬──────┘
          ┌─────────────┼──────────────────┐
     score ≤ 30      31 – 70             > 70
          ▼             ▼                  ▼
    auto-approve   human review       block + alert
                  (graph pauses with
                   interrupt(); the
                   dashboard resumes it)
```

Severity weights: low 10, medium 35, high 60, critical 80 (each finding code counted once, capped at 100).
Every agent step is written to `audit_log` and streamed live to the browser.

## Project layout

```
backend/
  app/
    agents/      extractor, validator, fraud_detector, risk_scorer, approver
    graph/       LangGraph state, routing and workflow
    services/    runner (run / resume a graph thread)
    api/         FastAPI routers
    db/          schema.sql, database helpers, seed script
    llm.py       Gemini wrapper (structured output, PDF/image parts)
  cli.py         batch processing
  evaluate.py    precision / recall vs. labels
  tests/         pytest (no database or API key needed)
frontend/
  src/pages/     Dashboard, Invoices, InvoiceDetail, Upload
docker-compose.yml  PostgreSQL
```

## Setup

Prerequisites: Docker Desktop, Node 18+, and a Gemini API key (https://aistudio.google.com/apikey).
The backend and PostgreSQL run in Docker. The frontend runs locally.

```bash
# 1. Configuration: set GEMINI_API_KEY in backend/.env
copy backend\.env.example backend\.env      # macOS/Linux: cp backend/.env.example backend/.env

# 2. Start PostgreSQL + the API (http://localhost:8000, docs at /docs)
docker compose up -d --build

# 3. Seed sample data: 15 vendors, POs, history, 50 invoice PDFs + labels.csv (in backend/data/)
docker compose exec backend python -m app.db.seed

# 4. Frontend (http://localhost:5173)
cd frontend
npm install
npm run dev
```

Batch-process the 50 sample invoices and score the results:

```bash
docker compose exec backend python cli.py data/invoices    # --reset to start over, --limit 5 to try a few
docker compose exec backend python evaluate.py             # precision, recall, false positive rate
```

The API reloads automatically when you edit files in `backend/app`. Run `docker compose logs -f backend`
to see the agent logs, including alerts for blocked invoices.

### Running the backend without Docker

On machines where the `psycopg` driver loads (on some Windows 11 PCs, Smart App Control blocks it),
you can run the backend natively:

```bash
cd backend
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt
python -m app.db.seed
uvicorn app.main:app --reload
```

Targets: recall ≥ 80%, false positive rate ≤ 10%.

## Accounts and roles

Everyone must sign in. Anyone can create an account on the **Register** page; new accounts are **Users**.

| | User (AP clerk) | Admin (finance manager) |
|---|---|---|
| Sign in, view dashboard and all invoices | ✓ | ✓ |
| Upload invoices | ✓ | ✓ |
| Approve / reject invoices in the review queue | – | ✓ |
| Manage users (add, change role, deactivate) | – | ✓ |

This is the finance "maker-checker" control: the person who submits an invoice can't also approve its payment.
Every invoice records who uploaded it and who decided it.

- The first **admin** is created on startup from `ADMIN_EMAIL` / `ADMIN_PASSWORD` in `.env` when the database has no
  users. The seed script also creates it, plus a demo user (`user@invoiceguard.local` / `User@12345`).
  **Change these passwords** for anything beyond a local demo.
- Sessions are signed JWTs in an httpOnly cookie (8 hours). Passwords are hashed with scrypt.
- Admins can't remove their own admin access, so there is always at least one active admin.

## Demo script

1. Open **Upload**, drop `backend/data/invoices/inv_XX.pdf` (see `data/labels.csv` for which ones are
   fraudulent) and watch the five agents run live.
2. A bank-account-change or duplicate invoice is **blocked** with an explanation.
3. An unapproved-vendor or price-spike invoice is **paused for review**. Open it, add a note and click
   **Approve** or **Reject**. The paused LangGraph thread resumes from its Postgres checkpoint.
4. The **Dashboard** shows status counts, risk distribution and the most common findings.

## Tests

```bash
docker compose exec backend pytest      # or locally: cd backend && .venv\Scripts\python -m pytest
```

The tests cover the validator, the fraud rules, scoring and routing, and the full LangGraph workflow
(with an in-memory checkpointer and fake agents), including pause and resume for human review. They also
cover password hashing and session tokens, sign-up and sign-in, and the role rules (only admins can decide
invoices or manage users).

## Configuration (`backend/.env`)

| Variable | Default | Meaning |
|---|---|---|
| `GEMINI_API_KEY` | – | Gemini API key |
| `MODEL` | `gemini-3.5-flash-lite` | Gemini model used by all agents. Free tier quotas are per model; on a paid plan try `gemini-3.6-flash` or `gemini-4-argon` |
| `GEMINI_RPM` | `5` | Max Gemini requests per minute (free tier limit). `0` = no limit |
| `DATABASE_URL` | local Docker DB | PostgreSQL connection string |
| `JWT_SECRET` | dev value | Secret for signing sign-in sessions; use a long random value |
| `JWT_EXPIRE_HOURS` | `8` | How long a sign-in lasts |
| `COOKIE_SECURE` | `0` | Set `1` when served over HTTPS |
| `ADMIN_NAME` / `ADMIN_EMAIL` / `ADMIN_PASSWORD` | – | First admin account, created when there are no users |
| `APPROVAL_LIMIT` | `500000` | Invoices just below this are flagged |
| `PRICE_TOLERANCE` | `0.02` | Allowed invoice-vs-PO unit price difference |
| `PRICE_HISTORY_THRESHOLD` | `0.20` | Flag prices this far above the vendor's average |

All vendors, invoices and numbers in the sample data are fictional.
