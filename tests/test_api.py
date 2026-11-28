"""Tests for the API, with the agent replaced (no network) and a temporary database."""

import csv
import io
import sqlite3
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from PIL import Image

import api.main as main
from agent import Status
from config import settings
from llm import QuotaExhaustedError
from schema import Invoice
from validate import Issue

GOOD = Invoice.model_validate({
    "supplier": {"name": "ACME"}, "invoice_date": "2024-03-01", "currency": "EUR",
    "line_items": [{"description": "Widget", "quantity": "2", "unit_price": "5.00", "line_total": "10.00"}],
    "subtotal": "10.00", "tax": "1.90", "total": "11.90",
})


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "db_path", tmp_path / "test.db")
    monkeypatch.setattr(settings, "upload_dir", tmp_path / "uploads")
    monkeypatch.setattr(main, "run_agent", lambda pages: {
        "invoice": GOOD, "issues": [], "attempts": 1, "status": Status.APPROVED})
    return TestClient(main.app)


def _png(color: str = "white") -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (60, 40), color).save(buf, format="PNG")
    return buf.getvalue()


def _upload(client, data=None, name="inv.png"):
    return client.post("/invoices", files={"file": (name, data or _png(), "image/png")})


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_upload_stores_result_and_file(client):
    r = _upload(client)
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "approved" and body["reviewed"] is False
    assert body["invoice"]["total"] == "11.90"  # amounts stay exact strings
    assert settings.upload_dir.joinpath(body["file_path"].split("\\")[-1].split("/")[-1]).exists()


def test_upload_refuses_non_invoice_and_large_files(client, monkeypatch):
    assert _upload(client, b"hello", "notes.txt").status_code == 400
    monkeypatch.setattr(settings, "max_upload_mb", 0)
    assert _upload(client).status_code == 413
    assert client.get("/invoices").json() == []


def test_quota_exhausted_gives_503_and_stores_nothing(client, monkeypatch):
    def no_quota(pages):
        raise QuotaExhaustedError("PerDay")

    monkeypatch.setattr(main, "run_agent", no_quota)
    assert _upload(client).status_code == 503
    assert client.get("/invoices").json() == []


def test_list_and_filter(client, monkeypatch):
    _upload(client)
    monkeypatch.setattr(main, "run_agent", lambda pages: {
        "invoice": GOOD, "issues": [Issue("totals", ("total",), "does not add up")],
        "attempts": 3, "status": Status.NEEDS_REVIEW})
    _upload(client, _png("gray"))
    everything = client.get("/invoices").json()
    assert [i["status"] for i in everything] == ["needs_review", "approved"]  # newest first
    assert everything[0]["issues"] == 1 and everything[0]["supplier"] == "ACME"
    assert len(client.get("/invoices", params={"status": "needs_review"}).json()) == 1


def test_pages_are_served_as_jpeg(client):
    inv_id = _upload(client).json()["id"]
    assert client.get(f"/invoices/{inv_id}").json()["pages"] == 1
    r = client.get(f"/invoices/{inv_id}/pages/0")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    assert r.content.startswith(b"\xff\xd8")
    assert client.get(f"/invoices/{inv_id}/pages/1").status_code == 404
    assert client.get("/invoices/99/pages/0").status_code == 404


def test_get_missing_invoice_is_404(client):
    assert client.get("/invoices/99").status_code == 404
    assert client.post("/invoices/99/approve").status_code == 404


def test_correction_is_validated_and_needs_approval(client):
    inv_id = _upload(client).json()["id"]
    wrong = GOOD.model_dump(mode="json") | {"total": "19.10"}
    r = client.put(f"/invoices/{inv_id}", json=wrong)
    assert r.status_code == 200
    assert r.json()["status"] == "needs_review"
    assert [i["check"] for i in r.json()["issues"]] == ["totals"]
    assert client.put(f"/invoices/{inv_id}", json={"totl": "1"}).status_code == 422  # schema enforced

    r = client.post(f"/invoices/{inv_id}/approve")
    assert r.json()["status"] == "approved" and r.json()["reviewed"] is True


def test_delete_removes_invoice_and_file(client):
    keep, gone = _upload(client).json(), _upload(client, _png("gray")).json()
    file = Path(gone["file_path"])
    assert file.exists()
    assert client.delete(f"/invoices/{gone['id']}").status_code == 204
    assert not file.exists()
    assert client.get(f"/invoices/{gone['id']}").status_code == 404
    assert [i["id"] for i in client.get("/invoices").json()] == [keep["id"]]
    assert client.delete(f"/invoices/{gone['id']}").status_code == 404


def test_cannot_approve_when_nothing_was_read(client, monkeypatch):
    monkeypatch.setattr(main, "run_agent", lambda pages: {
        "invoice": None, "issues": [Issue("schema", (), "x")], "attempts": 3, "status": Status.NEEDS_REVIEW})
    inv_id = _upload(client).json()["id"]
    assert client.post(f"/invoices/{inv_id}/approve").status_code == 409


def test_export_only_approved_invoices(client, monkeypatch):
    _upload(client)
    monkeypatch.setattr(main, "run_agent", lambda pages: {
        "invoice": GOOD, "issues": [], "attempts": 3, "status": Status.NEEDS_REVIEW})
    _upload(client, _png("gray"))

    rows = list(csv.reader(io.StringIO(client.get("/export", params={"format": "csv"}).text)))
    assert len(rows) == 2  # header + the approved invoice
    assert rows[1][rows[0].index("total")] == "11.90"

    xlsx = client.get("/export")
    assert xlsx.headers["content-disposition"] == 'attachment; filename="invoices.xlsx"'  # browser downloads it
    wb = load_workbook(io.BytesIO(xlsx.content))
    assert wb["Invoices"].max_row == 2
    items = list(wb["Line items"].values)
    assert items[1][2:] == ("Widget", 2, 5, 10)  # numbers, usable in Excel formulas
    assert Decimal(str(wb["Invoices"].cell(2, rows[0].index("total") + 1).value)) == Decimal("11.9")


@pytest.mark.skipif(not main.FRONTEND_DIST.is_dir(), reason="frontend not built (npm run build)")
def test_built_frontend_is_served_next_to_the_api(client):
    page = client.get("/")
    assert page.status_code == 200 and "<title>InvoiceFlow</title>" in page.text
    assert client.get("/health").json()["status"] == "ok"  # API routes win over static files
    assert client.get("/invoices").json() == []


def test_cors_allows_vite_dev_server(client):
    r = client.options("/invoices", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_same_file_twice_is_refused_unless_allowed(client):
    first = _upload(client).json()
    r = _upload(client, name="again.png")
    assert r.status_code == 409
    assert r.json()["detail"]["duplicate_of"]["id"] == first["id"]
    assert len(client.get("/invoices").json()) == 1
    r = client.post("/invoices", params={"allow_duplicate": "true"}, files={"file": ("again.png", _png(), "image/png")})
    assert r.status_code == 201 and r.json()["id"] != first["id"]


def test_database_from_before_alembic_is_upgraded(client, tmp_path):
    """A database made by the old sqlite3 code (no sha256, no alembic_version) keeps its rows and gets hashes."""
    stored = tmp_path / "old.png"
    stored.write_bytes(_png())
    con = sqlite3.connect(settings.db_path)
    con.execute("CREATE TABLE invoices (id INTEGER PRIMARY KEY AUTOINCREMENT, filename TEXT NOT NULL,"
                " file_path TEXT NOT NULL, status TEXT NOT NULL, reviewed INTEGER NOT NULL, invoice TEXT,"
                " issues TEXT NOT NULL, attempts INTEGER NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)")
    con.execute("INSERT INTO invoices (filename, file_path, status, reviewed, invoice, issues, attempts, created_at,"
                " updated_at) VALUES ('old.png', ?, 'approved', 1, ?, '[]', 1, 'x', 'x')",
                (str(stored), GOOD.model_dump_json()))
    con.execute("INSERT INTO invoices (filename, file_path, status, reviewed, invoice, issues, attempts, created_at,"
                " updated_at) VALUES ('empty.png', 'gone.png', 'needs_review', 0, NULL, '[]', 3, 'x', 'x')")
    con.commit()
    con.close()

    assert _upload(client).status_code == 409  # the stored file was hashed
    old, empty = client.get("/invoices/1").json(), main.db.get(2)
    assert old["reviewed"] is True and old["invoice"]["total"] == "11.90"
    assert empty["invoice"] is None


def test_migrations_match_the_model(tmp_path):
    """Fails when InvoiceRow changed without a new migration (uv run alembic revision --autogenerate)."""
    cfg = main.db.alembic_config(f"sqlite:///{tmp_path / 'check.db'}")
    command.upgrade(cfg, "head")
    command.check(cfg)
