"""Shared test setup."""

import pytest

from config import settings


@pytest.fixture(autouse=True)
def _temporary_data_dir(tmp_path, monkeypatch):
    """Tests never write logs, caches or data into the real data/ folder."""
    monkeypatch.setattr(settings, "data_dir", tmp_path / "data")
