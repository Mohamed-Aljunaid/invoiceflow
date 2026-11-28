"""Alembic environment: runs the migrations in versions/ against the invoices database."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from api.db import Base
from config import settings

config = context.config
if config.cmd_opts is not None and config.config_file_name:  # command line only: keep the app's own logging
    fileConfig(config.config_file_name)

url = config.get_main_option("sqlalchemy.url") or f"sqlite:///{settings.db_path.resolve()}"

with create_engine(url, poolclass=NullPool).connect() as connection:
    # render_as_batch: SQLite cannot alter most columns in place, so Alembic copies the table instead
    context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()
