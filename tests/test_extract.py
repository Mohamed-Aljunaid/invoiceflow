"""Tests for extraction, with a fake provider (no network)."""

from datetime import date
from decimal import Decimal

import pytest

from extract import PROMPT, ExtractionError, extract, llm_schema


class FakeProvider:
    def __init__(self, answer):
        self.answer = answer

    def generate_json(self, prompt, images, schema):
        self.args = (prompt, images, schema)
        return self.answer


def _answer(**over):
    base = {
        "supplier": {"name": "ACME", "address": None},
        "buyer": {"name": None, "address": None},
        "invoice_number": "INV-1", "invoice_date": "2024-03-01", "due_date": None,
        "currency": "EUR",
        "line_items": [{"description": "Widget", "quantity": "2", "unit_price": "5.00", "line_total": "10.00"}],
        "subtotal": "10.00", "discount": None, "tax": "1.90", "total": "11.90",
    }
    return {**base, **over}


def test_schema_has_every_invoice_field_as_nullable_string():
    s = llm_schema()
    assert set(s["required"]) == set(s["properties"]) >= {"supplier", "line_items", "total", "invoice_date"}
    assert s["properties"]["total"]["type"] == ["string", "null"]
    item = s["properties"]["line_items"]["items"]
    assert item["properties"]["description"]["type"] == "string"  # required in the schema


def test_extract_parses_answer_into_invoice():
    fake = FakeProvider(_answer())
    inv = extract([b"page1", b"page2"], provider=fake)
    assert inv.total == Decimal("11.90")
    assert inv.invoice_date == date(2024, 3, 1)
    assert inv.line_items[0].quantity == Decimal("2")
    prompt, images, schema = fake.args
    assert images == [b"page1", b"page2"]
    assert schema == llm_schema()


def test_prompt_includes_field_definitions():
    assert "line_total" in PROMPT and "before** tax" in PROMPT


def test_unparseable_answer_raises_with_raw_answer():
    bad = _answer(total="see attached")
    with pytest.raises(ExtractionError) as e:
        extract([b"p"], provider=FakeProvider(bad))
    assert e.value.raw["total"] == "see attached"


def test_messy_answer_is_normalised():
    messy = _answer(total="1.234,50 €", currency="€", invoice_date="05/03/2024", discount="-10.00")
    inv = extract([b"p"], provider=FakeProvider(messy))
    assert inv.total == Decimal("1234.50")
    assert inv.currency == "EUR"
    assert inv.invoice_date == date(2024, 3, 5)
    assert inv.discount == Decimal("10.00")


def test_no_pages_is_an_error():
    with pytest.raises(ValueError):
        extract([], provider=FakeProvider({}))
