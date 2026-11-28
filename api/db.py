"""Storage for processed invoices: one table, SQLAlchemy on SQLite.

The table is created and upgraded by the Alembic migrations in migrations/, which run
automatically the first time a database file is used. After changing InvoiceRow, add a
migration: uv run alembic revision --autogenerate -m "what changed"
"""

import hashlib
from datetime import datetime, timezone
from functools import cache
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import JSON, Engine, create_engine, delete as sql_delete, select, update as sql_update
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column
from sqlalchemy.pool import NullPool

from config import settings

ROOT = Path(__file__).parent.parent


class Base(DeclarativeBase):
    pass


class InvoiceRow(Base):
    """One uploaded file and what was read from it."""

    __tablename__ = "invoices"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    filename: Mapped[str]  # the uploaded name, for display only
    file_path: Mapped[str]  # where the file is stored
    sha256: Mapped[str | None]  # of the file bytes, to spot the same file uploaded twice
    status: Mapped[str]  # approved | needs_review
    reviewed: Mapped[bool]  # true once a human approved it
    invoice: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))  # null if nothing could be read
    issues: Mapped[list] = mapped_column(JSON)  # failed checks
    attempts: Mapped[int]
    created_at: Mapped[str]  # ISO timestamps in UTC
    updated_at: Mapped[str]


def alembic_config(url: str) -> Config:
    """Alembic settings for a database URL (used here and by migrations/env.py via alembic.ini)."""
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


@cache
def _engine_for(path: Path) -> Engine:
    path.parent.mkdir(parents=True, exist_ok=True)
    url = f"sqlite:///{path}"
    command.upgrade(alembic_config(url), "head")  # create or upgrade the table
    return create_engine(url, poolclass=NullPool)  # a connection per call, so Windows never keeps the file locked


def _session() -> Session:
    return Session(_engine_for(settings.db_path.resolve()))


def file_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _row(r: InvoiceRow) -> dict:
    return {c.name: getattr(r, c.name) for c in InvoiceRow.__table__.columns}


def insert(filename: str, file_path: str, sha256: str, status: str, invoice: dict | None, issues: list,
           attempts: int) -> int:
    """Store a processed invoice; returns its id."""
    with _session() as s, s.begin():
        row = InvoiceRow(filename=filename, file_path=file_path, sha256=sha256, status=status, reviewed=False,
                         invoice=invoice, issues=issues, attempts=attempts, created_at=_now(), updated_at=_now())
        s.add(row)
        s.flush()  # assigns the id
        return row.id


def all_invoices(status: str | None = None) -> list[dict]:
    """Every invoice, newest first; optionally only one status."""
    query = select(InvoiceRow).order_by(InvoiceRow.id.desc())
    if status:
        query = query.where(InvoiceRow.status == status)
    with _session() as s:
        return [_row(r) for r in s.scalars(query)]


def get(invoice_id: int) -> dict | None:
    with _session() as s:
        r = s.get(InvoiceRow, invoice_id)
        return _row(r) if r else None


def find_by_hash(sha256: str) -> dict | None:
    """The oldest invoice stored from a file with these exact bytes, if any."""
    with _session() as s:
        r = s.scalars(select(InvoiceRow).where(InvoiceRow.sha256 == sha256).order_by(InvoiceRow.id).limit(1)).first()
        return _row(r) if r else None


def delete(invoice_id: int) -> None:
    with _session() as s, s.begin():
        s.execute(sql_delete(InvoiceRow).where(InvoiceRow.id == invoice_id))


def update(invoice_id: int, **fields) -> None:
    """Update the given columns, e.g. update(5, status="approved", reviewed=True)."""
    with _session() as s, s.begin():
        s.execute(sql_update(InvoiceRow).where(InvoiceRow.id == invoice_id).values(**fields, updated_at=_now()))
