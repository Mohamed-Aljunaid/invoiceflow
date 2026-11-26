"""Smoke test: every package in the skeleton imports."""

import importlib

import pytest

PACKAGES = ["agent", "api", "eval", "extract", "ingest", "llm", "schema", "validate"]


@pytest.mark.parametrize("name", PACKAGES)
def test_package_imports(name):
    importlib.import_module(name)
