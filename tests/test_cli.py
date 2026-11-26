"""Tests for the extraction CLI, with the LLM call replaced."""

import io
import json

from PIL import Image

import extract.__main__ as cli
from extract import ExtractionError
from schema import Invoice


def _png(tmp_path):
    f = tmp_path / "inv.png"
    Image.new("RGB", (50, 50), "white").save(f)
    return f


def test_prints_invoice_json(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "extract", lambda pages: Invoice(invoice_number="A1", total="9.50"))
    assert cli.main([str(_png(tmp_path))]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["invoice_number"] == "A1" and out["total"] == "9.50"


def test_extraction_error_shows_raw_answer(tmp_path, monkeypatch, capsys):
    def fail(pages):
        raise ExtractionError("bad total", {"total": "??"})

    monkeypatch.setattr(cli, "extract", fail)
    assert cli.main([str(_png(tmp_path))]) == 1
    assert '"total": "??"' in capsys.readouterr().err


def test_unreadable_file(tmp_path, capsys):
    f = tmp_path / "notes.txt"
    f.write_text("hello")
    assert cli.main([str(f)]) == 2
    assert cli.main([str(tmp_path / "missing.pdf")]) == 2
