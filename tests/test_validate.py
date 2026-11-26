"""Tests for the rule checks."""

import random
from datetime import date

import pytest

from eval.own_set import COUNT, SEED, make_invoice
from schema import Invoice
from validate import validate
from validate.rules import check_dates


def _inv(**kw):
    base = {"supplier": {"name": "ACME"}, "invoice_date": "2024-03-01", "total": "11.90"}
    return Invoice.model_validate({**base, **kw})


def _checks(inv):
    return [i.check for i in validate(inv)]


ROWS = [
    {"description": "A", "quantity": "2", "unit_price": "2.50", "line_total": "5.00"},
    {"description": "B", "quantity": "1", "unit_price": "5.00", "line_total": "5.00"},
]


def test_every_generated_invoice_passes():
    rng = random.Random(SEED)
    for i in range(COUNT):
        inv, _ = make_invoice(i, rng)
        assert validate(inv) == [], f"own_{i:02d}"


def test_correct_invoice_passes():
    assert validate(_inv(line_items=ROWS, subtotal="10.00", tax="1.90")) == []


def test_receipt_with_only_four_fields_passes():
    assert validate(_inv()) == []


@pytest.mark.parametrize("missing", ["total", "invoice_date"])
def test_required_fields(missing):
    issues = validate(_inv(**{missing: None}))
    assert [(i.check, i.fields) for i in issues] == [("required", (missing,))]


def test_line_math_names_the_row():
    rows = [ROWS[0], {**ROWS[1], "line_total": "5.50"}]
    issues = validate(_inv(line_items=rows, total="10.50"))  # rows add up, row 2 is wrong
    assert [i.check for i in issues] == ["line_math"]
    assert issues[0].fields[2] == "line_items.1.line_total"
    assert "= 5.00, but line total is 5.50" in issues[0].message


def test_line_math_allows_rounding():
    row = {"description": "Hours", "quantity": "7.5", "unit_price": "32.99", "line_total": "247.43"}  # 247.425
    assert validate(_inv(line_items=[row], total="247.43")) == []


def test_lines_must_add_up_to_subtotal():
    issues = validate(_inv(line_items=ROWS, subtotal="11.00", tax="0.90"))
    assert [i.check for i in issues] == ["lines_sum"]
    assert "add up to 10.00, but subtotal is 11.00" in issues[0].message


def test_lines_add_up_to_total_when_only_total_printed():
    assert validate(_inv(line_items=ROWS, total="10.00")) == []
    assert _checks(_inv(line_items=ROWS, total="12.00")) == ["lines_sum"]


def test_totals_with_discount_and_tax():
    assert validate(_inv(subtotal="100.00", discount="10.00", tax="9.00", total="99.00")) == []
    issues = validate(_inv(subtotal="100.00", discount="10.00", tax="9.00", total="109.00"))
    assert [i.check for i in issues] == ["totals"]
    assert "= 99.00, but total is 109.00" in issues[0].message


def test_tax_inclusive_receipt_passes():
    # "Price inclusive of GST": total equals subtotal, tax printed for information
    assert validate(_inv(subtotal="8.20", tax="0.46", total="8.20")) == []


def test_cash_rounding_to_005_is_accepted():
    assert validate(_inv(subtotal="13.00", tax="0.78", total="13.80")) == []  # 13.78 paid as 13.80
    assert _checks(_inv(subtotal="13.00", tax="0.78", total="13.83")) == ["totals"]  # not a 0.05 step


def test_tax_inclusive_line_amounts_are_accepted():
    rows = [{"description": "Tiger Bucket", "quantity": "1", "unit_price": "55.00", "line_total": "58.30"},
            {"description": "Peanuts", "quantity": "1", "unit_price": "5.50", "line_total": "5.83"}]
    assert validate(_inv(line_items=rows, subtotal="60.50", tax="3.63", total="64.15")) == []


def test_misread_quantity_is_still_caught_on_tax_inclusive_receipt():
    rows = [{"description": "CR-CHOCLT", "quantity": "15", "unit_price": "0.72", "line_total": "7.92"}]
    assert "line_math" in _checks(_inv(line_items=rows, subtotal="7.47", tax="0.45", total="7.92"))


def test_one_digit_off_is_caught():
    assert _checks(_inv(subtotal="100.00", tax="9.00", total="190.00")) == ["totals"]


def test_dates():
    today = date(2026, 11, 26)
    assert check_dates(_inv(due_date="2024-02-01"), today)[0].fields == ("invoice_date", "due_date")
    assert check_dates(_inv(invoice_date="2027-01-01"), today)[0].fields == ("invoice_date",)
    assert check_dates(_inv(invoice_date="1975-01-01"), today)[0].fields == ("invoice_date",)
    assert check_dates(_inv(due_date="2024-03-01"), today) == []  # same day is fine


def test_missing_values_skip_arithmetic_checks():
    rows = [{"description": "A", "quantity": None, "unit_price": "2.50", "line_total": None}]
    assert validate(_inv(line_items=rows, subtotal="10.00", total="10.00")) == []
