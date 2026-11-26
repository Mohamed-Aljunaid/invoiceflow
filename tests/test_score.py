"""Tests for strict field-level scoring."""

from decimal import Decimal

import pytest

from eval.score import SCALAR_FIELDS, Counts, field_errors, normalise, score, score_line_items
from schema import Invoice


@pytest.mark.parametrize(
    "pred, gt, expected",
    [
        ("a", "a", (1, 0, 0)),
        ("a", "b", (0, 1, 1)),  # wrong value: both FP and FN
        ("a", None, (0, 1, 0)),
        (None, "b", (0, 0, 1)),
        (None, None, (0, 0, 0)),
    ],
)
def test_counts(pred, gt, expected):
    c = Counts()
    c.add(pred, gt)
    assert (c.tp, c.fp, c.fn) == expected


def test_prf():
    c = Counts(tp=8, fp=2, fn=4)
    p, r, f1 = c.prf()
    assert (p, round(r, 4), round(f1, 4)) == (0.8, 0.6667, 0.7273)
    assert Counts().prf() == (0.0, 0.0, 0.0)


def test_text_ignores_case_commas_and_spacing():
    a = normalise("supplier.address", "12, JALAN TAMPOI 7/4,KAWASAN  PERINDUSTRIAN")
    b = normalise("supplier.address", "12, Jalan Tampoi 7/4, Kawasan Perindustrian")
    assert a == b
    assert normalise("supplier.address", "16424 Timothy Mission Markville") == normalise(
        "supplier.address", "16424 Timothy Mission, Markville"
    )


def test_strict_on_digits_and_invoice_number_case():
    assert normalise("supplier.address", "AK 5894") != normalise("supplier.address", "AK 58294")
    assert normalise("invoice_number", " INV-1 ") == "INV-1"
    assert normalise("invoice_number", "inv-1") != normalise("invoice_number", "INV-1")


def test_score_overall_and_per_field():
    gt = Invoice(invoice_number="A1", total=Decimal("10.80"), currency="EUR")
    good = Invoice(invoice_number="A1", total=Decimal("10.8"), currency="EUR")  # 10.8 == 10.80
    bad = Invoice(invoice_number="A1", total=Decimal("10.08"), currency="USD", tax=Decimal("1"))
    counts = score([(good, gt), (bad, gt), (None, gt)], SCALAR_FIELDS)
    assert (counts["total"].tp, counts["total"].fp, counts["total"].fn) == (1, 1, 2)
    assert (counts["tax"].tp, counts["tax"].fp, counts["tax"].fn) == (0, 1, 0)
    assert counts["overall"].tp == 2 + 1 + 1  # invoice_number x2, total x1, currency x1
    assert counts["buyer.name"].tp + counts["buyer.name"].fp + counts["buyer.name"].fn == 0


def _inv(*rows):
    return Invoice(line_items=[
        {"description": d, "quantity": q, "unit_price": u, "line_total": t} for d, q, u, t in rows
    ])


A = ("Widget", "2", "5.00", "10.00")
B = ("Gadget", "1", "7.50", "7.50")
C = ("Cable", "3", "2.00", "6.00")


def _counts(pred, gt, key):
    c = score_line_items([(pred, gt)])[key]
    return c.tp, c.fp, c.fn


def test_line_items_perfect_even_in_other_order():
    assert _counts(_inv(B, A), _inv(A, B), "row exact") == (2, 0, 0)
    assert _counts(_inv(B, A), _inv(A, B), "overall") == (8, 0, 0)


def test_missing_row_does_not_shift_later_rows():
    assert _counts(_inv(A, C), _inv(A, B, C), "row exact") == (2, 0, 1)
    assert _counts(_inv(A, C), _inv(A, B, C), "line_items.line_total") == (2, 0, 1)


def test_extra_row_is_false_positive():
    assert _counts(_inv(A, B, C), _inv(A, B), "row exact") == (2, 1, 0)


def test_one_wrong_digit_breaks_the_row_but_not_other_columns():
    wrong = ("Widget", "2", "5.00", "10.01")
    assert _counts(_inv(wrong), _inv(A), "row exact") == (0, 1, 1)
    assert _counts(_inv(wrong), _inv(A), "line_items.line_total") == (0, 1, 1)
    assert _counts(_inv(wrong), _inv(A), "line_items.description") == (1, 0, 0)


def test_failed_extraction_misses_every_row():
    assert _counts(None, _inv(A, B), "row exact") == (0, 0, 2)


def test_field_errors_lists_only_wrong_fields():
    gt = Invoice(invoice_number="A1", total=Decimal("10.80"), supplier={"name": "ACME LTD"})
    pred = Invoice(invoice_number="A2", total=Decimal("10.8"), supplier={"name": "Acme Ltd"}, currency="USD")
    errs = field_errors(pred, gt, SCALAR_FIELDS)
    assert errs == [("invoice_number", "A2", "A1"), ("currency", "USD", None)]


def test_only_listed_fields_are_scored():
    gt = Invoice(total=Decimal("5"))
    pred = Invoice(total=Decimal("5"), invoice_number="X")
    counts = score([(pred, gt)], ["total"])
    assert set(counts) == {"total", "overall"}
    assert counts["overall"].fp == 0
