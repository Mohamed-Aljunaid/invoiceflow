"""FastAPI app: upload invoices, review and correct them, export the approved ones.

Run: uv run uvicorn api.main:app --reload
After `npm run build` in frontend/, the same command also serves the app at http://localhost:8000.
"""

import csv
import io
import re
import uuid
from dataclasses import asdict
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from openpyxl import Workbook

from agent import run_agent
from agent.metrics import read_log, summarize
from api import db
from config import settings
from ingest import load_pages
from llm import RetryableError
from schema import Invoice, flatten
from validate import validate

app = FastAPI(title="InvoiceFlow")
app.add_middleware(
    CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"]
)

INVOICE_COLUMNS = list(flatten(Invoice()))
ITEM_COLUMNS = ["description", "quantity", "unit_price", "line_total"]


def _found(invoice_id: int) -> dict:
    record = db.get(invoice_id)
    if record is None:
        raise HTTPException(404, f"invoice {invoice_id} not found")
    return record


def _summary(r: dict) -> dict:
    inv = r["invoice"] or {}
    return {
        "id": r["id"], "filename": r["filename"], "status": r["status"], "reviewed": r["reviewed"],
        "supplier": (inv.get("supplier") or {}).get("name"), "invoice_number": inv.get("invoice_number"),
        "total": inv.get("total"), "currency": inv.get("currency"),
        "issues": len(r["issues"]), "created_at": r["created_at"],
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "provider": settings.llm_provider}


@app.get("/metrics")
def metrics() -> dict:
    """Review rate, latency, retries, tokens and failed checks from the local log."""
    return summarize(read_log())


@app.post("/invoices", status_code=201)
def upload(file: UploadFile, allow_duplicate: bool = False) -> dict:
    """Read the invoice with the agent and store the result (takes a few seconds per page).

    The same file uploaded again is refused with 409 (naming the earlier invoice) unless allow_duplicate is set.
    """
    data = file.file.read(settings.max_upload_mb * 2**20 + 1)
    if len(data) > settings.max_upload_mb * 2**20:
        raise HTTPException(413, f"file is larger than {settings.max_upload_mb} MB")
    sha256 = db.file_hash(data)
    if not allow_duplicate and (earlier := db.find_by_hash(sha256)):
        raise HTTPException(409, {
            "message": f"the same file was already uploaded as {earlier['filename']} (invoice {earlier['id']})",
            "duplicate_of": _summary(earlier),
        })
    try:
        pages = load_pages(data)
    except ValueError as e:
        raise HTTPException(400, f"not a readable PDF or image: {e}") from None
    # shortcut: the agent runs inside the request (5-20 s); move to a background job if uploads pile up
    try:
        out = run_agent(pages)
    except RetryableError as e:
        raise HTTPException(503, f"the model is not available right now, try again later: {e}") from None

    name = file.filename or "upload"
    suffix = re.sub(r"[^a-z0-9.]", "", (name.rsplit(".", 1)[-1] if "." in name else "").lower())[:5]
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    path = settings.upload_dir / f"{uuid.uuid4().hex}.{suffix or 'bin'}"
    path.write_bytes(data)

    invoice = out["invoice"].model_dump(mode="json") if out["invoice"] else None
    new_id = db.insert(name, str(path), sha256, out["status"].value, invoice, [asdict(i) for i in out["issues"]], out["attempts"])
    return db.get(new_id)


@app.get("/invoices")
def list_invoices(status: Literal["approved", "needs_review"] | None = None) -> list[dict]:
    return [_summary(r) for r in db.all_invoices(status)]


@lru_cache(maxsize=16)  # rendering a PDF takes a moment; keep recently viewed files
def _pages(file_path: str) -> tuple[bytes, ...]:
    return tuple(load_pages(Path(file_path)))


@app.get("/invoices/{invoice_id}")
def get_invoice(invoice_id: int) -> dict:
    record = _found(invoice_id)
    return {**record, "pages": len(_pages(record["file_path"]))}


@app.get("/invoices/{invoice_id}/pages/{page}")
def get_page(invoice_id: int, page: int) -> Response:
    """Page `page` (0-based) of the uploaded file as a JPEG, for the review screen."""
    pages = _pages(_found(invoice_id)["file_path"])
    if not 0 <= page < len(pages):
        raise HTTPException(404, f"invoice {invoice_id} has {len(pages)} page(s)")
    return Response(pages[page], media_type="image/jpeg")


@app.put("/invoices/{invoice_id}")
def correct_invoice(invoice_id: int, invoice: Invoice) -> dict:
    """Save a human correction. The checks run again, and a person must approve it afterwards."""
    _found(invoice_id)
    issues = [asdict(i) for i in validate(invoice)]
    db.update(invoice_id, invoice=invoice.model_dump(mode="json"), issues=issues,
              status="needs_review", reviewed=0)
    return db.get(invoice_id)


@app.post("/invoices/{invoice_id}/approve")
def approve(invoice_id: int) -> dict:
    """A human approves the invoice, also when checks fail (some printed invoices do not add up)."""
    record = _found(invoice_id)
    if record["invoice"] is None:
        raise HTTPException(409, "nothing was read from this file; enter the values with PUT first")
    db.update(invoice_id, status="approved", reviewed=1)
    return db.get(invoice_id)


@app.delete("/invoices/{invoice_id}", status_code=204)
def delete_invoice(invoice_id: int) -> Response:
    """Delete the invoice and its uploaded file. Cannot be undone."""
    record = _found(invoice_id)
    db.delete(invoice_id)
    Path(record["file_path"]).unlink(missing_ok=True)
    return Response(status_code=204)


@app.get("/export")
def export(format: Literal["xlsx", "csv"] = Query("xlsx")) -> Response:
    """Approved invoices as Excel (invoices and line items sheets) or CSV (one row per invoice)."""
    records = [r for r in db.all_invoices("approved") if r["invoice"]]
    invoices = [(r, Invoice.model_validate(r["invoice"])) for r in records]
    header = ["id", "file", *INVOICE_COLUMNS]
    rows = [[r["id"], r["filename"], *flatten(inv).values()] for r, inv in invoices]

    if format == "csv":
        buf = io.StringIO()
        csv.writer(buf).writerows([header, *rows])
        return Response(buf.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": 'attachment; filename="invoices.csv"'})

    wb = Workbook()
    sheet = wb.active
    sheet.title = "Invoices"
    for row in [header, *rows]:
        sheet.append(row)
    items = wb.create_sheet("Line items")
    items.append(["invoice id", "file", *ITEM_COLUMNS])
    for r, inv in invoices:
        for li in inv.line_items:
            items.append([r["id"], r["filename"], *(getattr(li, c) for c in ITEM_COLUMNS)])
    buf = io.BytesIO()
    wb.save(buf)
    return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="invoices.xlsx"'})


# The built frontend (cd frontend; npm run build), so one command serves the whole app.
# Mounted last: every API route above takes precedence over the static files.
FRONTEND_DIST = Path(__file__).parent.parent / "frontend" / "dist"
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
else:
    @app.get("/", include_in_schema=False)
    def root() -> RedirectResponse:
        """No built frontend: send visitors to the API docs instead of a 404."""
        return RedirectResponse("/docs")
