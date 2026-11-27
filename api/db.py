"""SQLite storage for processed invoices (one table, stdlib sqlite3, a connection per call)."""

import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS invoices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT NOT NULL,         -- the uploaded name, for display only
    file_path TEXT NOT NULL,        -- where the file is stored
    sha256 TEXT,                    -- of the file bytes, to spot the same file uploaded twice
    status TEXT NOT NULL,           -- approved | needs_review
    reviewed INTEGER NOT NULL,      -- 1 once a human approved it
    invoice TEXT,                   -- Invoice JSON, null if nothing could be read
    issues TEXT NOT NULL,           -- JSON list of failed checks
    attempts INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
)"""


def _connect() -> sqlite3.Connection:
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(settings.db_path)
    con.row_factory = sqlite3.Row
    con.execute(SCHEMA)
    if "sha256" not in {c["name"] for c in con.execute("PRAGMA table_info(invoices)")}:
        _add_hashes(con)
    return con


def file_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _add_hashes(con: sqlite3.Connection) -> None:
    """Upgrade a database made before duplicate detection: add the column and hash the stored files."""
    with con:
        con.execute("ALTER TABLE invoices ADD COLUMN sha256 TEXT")
        for r in con.execute("SELECT id, file_path FROM invoices").fetchall():
            path = Path(r["file_path"])
            if path.exists():
                con.execute("UPDATE invoices SET sha256 = ? WHERE id = ?", (file_hash(path.read_bytes()), r["id"]))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _row(r: sqlite3.Row) -> dict:
    d = dict(r)
    d["invoice"] = json.loads(d["invoice"]) if d["invoice"] else None
    d["issues"] = json.loads(d["issues"])
    d["reviewed"] = bool(d["reviewed"])
    return d


def insert(filename: str, file_path: str, sha256: str, status: str, invoice: dict | None, issues: list,
           attempts: int) -> int:
    """Store a processed invoice; returns its id."""
    with closing(_connect()) as con, con:
        cur = con.execute(
            "INSERT INTO invoices (filename, file_path, sha256, status, reviewed, invoice, issues, attempts,"
            " created_at, updated_at) VALUES (?, ?, ?, ?, 0, ?, ?, ?, ?, ?)",
            (filename, file_path, sha256, status, json.dumps(invoice) if invoice else None, json.dumps(issues),
             attempts, _now(), _now()),
        )
        return cur.lastrowid


def all_invoices(status: str | None = None) -> list[dict]:
    """Every invoice, newest first; optionally only one status."""
    with closing(_connect()) as con:
        sql, args = "SELECT * FROM invoices", ()
        if status:
            sql, args = sql + " WHERE status = ?", (status,)
        return [_row(r) for r in con.execute(sql + " ORDER BY id DESC", args)]


def get(invoice_id: int) -> dict | None:
    with closing(_connect()) as con:
        r = con.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
        return _row(r) if r else None


def find_by_hash(sha256: str) -> dict | None:
    """The oldest invoice stored from a file with these exact bytes, if any."""
    with closing(_connect()) as con:
        r = con.execute("SELECT * FROM invoices WHERE sha256 = ? ORDER BY id LIMIT 1", (sha256,)).fetchone()
        return _row(r) if r else None


def delete(invoice_id: int) -> None:
    with closing(_connect()) as con, con:
        con.execute("DELETE FROM invoices WHERE id = ?", (invoice_id,))


def update(invoice_id: int, **fields) -> None:
    """Update the given columns (invoice and issues are stored as JSON)."""
    for key in ("invoice", "issues"):
        if key in fields:
            fields[key] = json.dumps(fields[key])
    fields["updated_at"] = _now()
    cols = ", ".join(f"{k} = ?" for k in fields)  # keys come from our code, never from users
    with closing(_connect()) as con, con:
        con.execute(f"UPDATE invoices SET {cols} WHERE id = ?", (*fields.values(), invoice_id))
