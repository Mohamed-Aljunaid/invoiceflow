"""Tests for the own test set generator."""

import random
from decimal import ROUND_HALF_UP, Decimal

import pymupdf

from eval.own_set import COUNT, SEED, make_invoice, render_html, write_pdf


def _all():
    rng = random.Random(SEED)
    return [make_invoice(i, rng) for i in range(COUNT)]


def test_every_invoice_adds_up_and_has_line_items():
    for inv, _ in _all():
        assert inv.line_items
        lines = sum(li.line_total for li in inv.line_items)
        for li in inv.line_items:
            assert li.line_total == (li.quantity * li.unit_price).quantize(Decimal("0.01"), ROUND_HALF_UP)
        assert inv.subtotal in (None, lines)
        assert inv.total == lines - (inv.discount or 0) + (inv.tax or 0)


def test_set_has_the_promised_variety():
    invs = [inv for inv, _ in _all()]
    assert {inv.currency for inv in invs} == {"EUR", "GBP", "USD", "SDG", None}
    assert any(inv.subtotal is None for inv in invs)
    assert any(inv.discount for inv in invs)
    assert any(inv.due_date is None for inv in invs)
    assert any(inv.buyer.address is None for inv in invs)


def test_rendered_pdf_shows_the_ground_truth(tmp_path):
    inv, style = _all()[2]  # USD, simple layout
    pdf = tmp_path / "x.pdf"
    write_pdf(render_html(inv, style), pdf)
    # MuPDF's text layer uses non-breaking spaces and soft hyphens; the page image is normal.
    text = pymupdf.open(pdf)[0].get_text().replace("\xa0", " ").replace("\xad", "-")
    assert inv.invoice_number in text
    assert inv.supplier.name in text
    assert f"{inv.total:,.2f}" in text
    for li in inv.line_items:
        assert li.description in text


def test_hard_cases_are_present_and_truth_follows_the_schema():
    pairs = _all()
    assert sum(1 for _, s in pairs if s["ship_to"]) >= 5
    for inv, s in pairs:
        if s["ship_to"]:
            assert inv.buyer.name != s["ship_to"][0]  # buyer is bill-to, never ship-to
        if inv.due_date is None:
            assert s["terms"]  # only terms printed: due date is not calculated
        if len(s["tax_parts"]) > 1:
            assert inv.tax == sum(amt for _, amt in s["tax_parts"])
    assert any(len(s["tax_parts"]) > 1 for _, s in pairs)
    assert len({s["font"] for _, s in pairs}) == 5


def test_distractors_are_printed(tmp_path):
    inv, style = _all()[0]  # classic layout with a ship-to party and an order date
    pdf = tmp_path / "x.pdf"
    write_pdf(render_html(inv, style), pdf, style["font"])
    text = pymupdf.open(pdf)[0].get_text().replace("\xa0", " ").replace("\xad", "-")
    for printed in (style["ship_to"][0], style["order_no"], style["customer_id"], inv.buyer.name):
        assert printed in text