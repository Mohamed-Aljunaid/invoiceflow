"""Add sha256 (duplicate-upload warning) and fill it in for files already stored.

Databases upgraded by the pre-Alembic code already have the column; only empty
hashes are filled in then.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-28
"""

import hashlib
from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    if "sha256" not in {c["name"] for c in sa.inspect(conn).get_columns("invoices")}:
        op.add_column("invoices", sa.Column("sha256", sa.String, nullable=True))
    rows = conn.execute(sa.text("SELECT id, file_path FROM invoices WHERE sha256 IS NULL")).all()
    for invoice_id, file_path in rows:
        path = Path(file_path)
        if path.exists():
            conn.execute(sa.text("UPDATE invoices SET sha256 = :h WHERE id = :id"),
                         {"h": hashlib.sha256(path.read_bytes()).hexdigest(), "id": invoice_id})


def downgrade() -> None:
    with op.batch_alter_table("invoices") as batch:
        batch.drop_column("sha256")
