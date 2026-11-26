"""Tests for normalising the model's raw answer."""

from datetime import date
from decimal import Decimal

import pytest

from extract.normalize import normalize, normalize_currency, parse_amount, parse_date


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1234.50", "1234.50"),
        ("1,234.50", "1234.50"),
        ("1.234,50", "1234.50"),
        ("1.234,50 €", "1234.50"),
        ("USD 1,234.50", "1234.50"),
        ("RM 8.20", "8.20"),
        ("$7.60", "7.60"),
        ("1 234,50", "1234.50"),
        ("1'234.50", "1234.50"),
        ("1,234,567.89", "1234567.89"),
        ("1.234.567,89", "1234567.89"),
        ("12,5", "12.5"),
        ("7,5", "7.5"),
        ("1,234", "1234"),  # comma + 3 digits = thousands
        ("0.5", "0.5"),
        ("-1.73", "-1.73"),
        ("(12.50)", "-12.50"),
        ("10", "10"),
    ],
)
def test_parse_amount(text, expected):
    assert parse_amount(text) == Decimal(expected)


@pytest.mark.parametrize("text", ["", "abc", "€"])
def test_parse_amount_rejects_non_numbers(text):
    with pytest.raises(ValueError):
        parse_amount(text)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("2024-03-01", date(2024, 3, 1)),
        ("05/03/2024", date(2024, 3, 5)),  # day-first
        ("12/28/2017", date(2017, 12, 28)),
        ("30.10.2024", date(2024, 10, 30)),
        ("30 October 2024", date(2024, 10, 30)),
        ("October 30, 2024", date(2024, 10, 30)),
        ("Oct 30, 2024", date(2024, 10, 30)),
        ("2024-03-01T00:00:00", date(2024, 3, 1)),
    ],
)
def test_parse_date(text, expected):
    assert parse_date(text) == expected


@pytest.mark.parametrize(
    "text, expected",
    [("EUR", "EUR"), ("eur", "EUR"), ("€", "EUR"), ("Euro", "EUR"), ("£", "GBP"), ("RM", "MYR"),
     ("US$", "USD"), ("$", None), ("dollars", None), ("SDG", "SDG")],
)
def test_normalize_currency(text, expected):
    assert normalize_currency(text) == expected


def test_normalize_full_answer():
    raw = {
        "supplier": {"name": "  ACME   Ltd ", "address": "1 Main St\n  Springfield \n\n"},
        "buyer": {"name": "N/A", "address": None},
        "invoice_number": " INV-1 ",
        "invoice_date": "05/03/2024",
        "due_date": "-",
        "currency": "€",
        "line_items": [{"description": " Widget\n", "quantity": "7,5", "unit_price": "1.000,00", "line_total": "7.500,00"}],
        "subtotal": "7.500,00",
        "discount": "-100,00",
        "tax": "null",
        "total": "garbled",
    }
    out = normalize(raw)
    assert out["supplier"] == {"name": "ACME Ltd", "address": "1 Main St, Springfield"}
    assert out["buyer"] == {"name": None, "address": None}
    assert out["invoice_number"] == "INV-1"
    assert out["invoice_date"] == date(2024, 3, 5)
    assert out["due_date"] is None
    assert out["currency"] == "EUR"
    assert out["line_items"][0] == {
        "description": "Widget", "quantity": Decimal("7.5"),
        "unit_price": Decimal("1000.00"), "line_total": Decimal("7500.00"),
    }
    assert out["discount"] == Decimal("100.00")
    assert out["tax"] is None
    assert out["total"] == "garbled"  # left for validation to report
    assert raw["total"] == "garbled" and raw["subtotal"] == "7.500,00"  # input not changed
