"""Invoice endpoints: upload, list, detail, live progress (SSE) and reviewer decisions."""

import asyncio
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse, Response
from sse_starlette.sse import EventSourceResponse

from ..auth.deps import get_current_user, require_admin
from ..config import settings
from ..db import database as db
from ..models import Decision, Resolution
from ..services import runner
from ..services.report import build_invoice_report

router = APIRouter(prefix="/api/invoices", tags=["invoices"], dependencies=[Depends(get_current_user)])

ALLOWED_TYPES = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".gif"}
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
FINAL_STATUSES = {"approved", "in_review", "blocked", "rejected", "fraud_confirmed", "needs_review", "failed"}


def _get_or_404(invoice_id: int) -> dict:
    invoice = db.get_invoice(invoice_id)
    if invoice is None:
        raise HTTPException(404, "Invoice not found")
    return invoice


@router.post("/upload", status_code=202)
async def upload_invoice(
    background: BackgroundTasks, file: UploadFile = File(...), user: dict = Depends(get_current_user)
) -> dict:
    name = Path(file.filename or "invoice").name
    suffix = Path(name).suffix.lower()
    if suffix not in ALLOWED_TYPES:
        raise HTTPException(400, f"Unsupported file type '{suffix}'. Use PDF, PNG, JPG, WEBP or GIF.")
    content = await file.read()
    if not content:
        raise HTTPException(400, "The file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File is larger than 20 MB.")

    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    path = settings.uploads_dir / f"{uuid.uuid4().hex}{suffix}"
    path.write_bytes(content)

    invoice_id = await run_in_threadpool(db.create_invoice, str(path), name, user["id"])
    background.add_task(runner.run_invoice, invoice_id)
    return {"id": invoice_id}


@router.get("")
def list_invoices(status: str | None = None, risk: str | None = None) -> list[dict]:
    return db.list_invoices(status, risk)


@router.get("/{invoice_id}")
def get_invoice(invoice_id: int) -> dict:
    invoice = db.get_invoice_detail(invoice_id)
    if invoice is None:
        raise HTTPException(404, "Invoice not found")
    invoice.pop("file_path", None)
    invoice.pop("thread_id", None)
    invoice["audit"] = db.get_audit(invoice_id)
    return invoice


@router.get("/{invoice_id}/report.pdf")
def download_report(invoice_id: int, user: dict = Depends(get_current_user)) -> Response:
    invoice = db.get_invoice_detail(invoice_id)
    if invoice is None:
        raise HTTPException(404, "Invoice not found")
    pdf = build_invoice_report(invoice, db.get_audit(invoice_id), generated_by=user["name"])
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", invoice.get("invoice_number") or f"invoice_{invoice_id}")
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="InvoiceGuard_report_{safe}.pdf"'},
    )


@router.get("/{invoice_id}/file")
def get_invoice_file(invoice_id: int) -> FileResponse:
    invoice = _get_or_404(invoice_id)
    path = Path(invoice["file_path"])
    if not path.exists():
        raise HTTPException(404, "File no longer exists")
    return FileResponse(path, filename=invoice["original_name"],
                        content_disposition_type="inline")


@router.get("/{invoice_id}/stream")
async def stream_progress(invoice_id: int, request: Request) -> EventSourceResponse:
    """Server-Sent Events: one 'step' event per audit-log row, then a 'done' event."""
    await run_in_threadpool(_get_or_404, invoice_id)

    async def events():
        last_id = 0
        while not await request.is_disconnected():
            invoice = await run_in_threadpool(db.get_invoice, invoice_id)
            rows = await run_in_threadpool(db.get_audit, invoice_id, last_id)
            for row in rows:
                last_id = row["id"]
                yield {"event": "step", "data": json.dumps(jsonable_encoder(row))}
            if invoice["status"] in FINAL_STATUSES:
                yield {"event": "done", "data": json.dumps({"status": invoice["status"]})}
                return
            await asyncio.sleep(0.5)

    return EventSourceResponse(events())


@router.post("/{invoice_id}/decision")
def decide(invoice_id: int, decision: Decision, admin: dict = Depends(require_admin)) -> dict:
    invoice = _get_or_404(invoice_id)
    if invoice["status"] != "in_review":
        raise HTTPException(409, f"Invoice is '{invoice['status']}', not waiting for review.")
    status = runner.resume_invoice(invoice_id, decision.action, decision.note, admin)
    return {"id": invoice_id, "status": status}


@router.post("/{invoice_id}/resolve")
def resolve_blocked(invoice_id: int, body: Resolution, admin: dict = Depends(require_admin)) -> dict:
    """Admin follow-up on a blocked invoice: release the payment (with a reason) or confirm fraud."""
    invoice = _get_or_404(invoice_id)
    if invoice["status"] != "blocked":
        raise HTTPException(409, f"Invoice is '{invoice['status']}', not blocked.")
    status = "approved" if body.action == "release" else "fraud_confirmed"
    db.update_invoice(
        invoice_id, status=status, decision_note=body.note,
        decided_by=admin["id"], decided_at=datetime.now(timezone.utc),
    )
    db.add_audit(invoice_id, "admin_override", "completed",
                 {"action": body.action, "by": admin["name"], "note": body.note, "status": status})
    return {"id": invoice_id, "status": status}
