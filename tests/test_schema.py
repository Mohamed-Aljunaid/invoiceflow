"""Tests for the invoice schema."""

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from schema import Invoice


def test_full_invoice_parses_from_json():
    inv = Invoice.model_validate_json(
        """{
        "supplier": {"name": " ACME Ltd ", "address": "1 Main St"},
        "buyer": {"name": "Bob"},
        "invoice_number": "INV-007",
        "invoice_date": "2024-03-01",
        "due_date": "2024-03-31",
        "currency": "USD",
        "line_items": [{"description": "Widget", "quantity": "2", "unit_price": "10.25", "line_total": "20.50"}],
        "subtotal": "20.50", "tax": "2.05", "total": "22.55"
    }"""
    )
    assert inv.supplier.name == "ACME Ltd"
    assert inv.invoice_date == date(2024, 3, 1)
    assert inv.line_items[0].line_total == Decimal("20.50")
    assert inv.total == Decimal("22.55")


def test_partial_invoice_like_sroie_is_valid():
    inv = Invoice.model_validate(
        {"supplier": {"name": "SHOP", "address": "KL"}, "invoice_date": "2018-01-05", "total": "9.00"}
    )
    assert inv.buyer.name is None
    assert inv.line_items == []


@pytest.mark.parametrize(
    "bad",
    [
        {"totl": "1"},  # unknown key
        {"currency": "usd"},  # not an ISO code
        {"invoice_date": "31/02/2024"},  # not ISO / not a real date
        {"total": "abc"},  # not an amount
        {"line_items": [{"quantity": "1"}]},  # description missing
    ],
)
def test_invalid_data_is_rejected(bad):
    with pytest.raises(ValidationError):
        Invoice.model_validate(bad)
