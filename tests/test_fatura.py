"""Tests for the FATURA converter, using annotation texts copied from real files."""

from datetime import date
from decimal import Decimal

import pytest

from eval.fatura import convert


def _ann(**fields):
    return {k: {"text": v} for k, v in fields.items()}


def test_full_template1_invoice():
    inv = convert(
        _ann(
            BUYER="Bill to:Denise Perez\n16424 Timothy Mission\nMarkville, AK 58294 US\n"
            "Tel:+(352)259-8443\nEmail:melvin40@example.net\nSite:http://smith.org/",
            DATE="Date: 20-Mar-2008",
            DUE_DATE="Due Date : 16-Oct-2016",
            DISCOUNT="DISCOUNT(1.85%): (-)  13.42",
            SELLER_ADDRESS="Address:16424 Timothy Mission\nMarkville, AK 58294 US",
            SUB_TOTAL="SUB_TOTAL : 725.30  EUR",
            TAX="TAX:VAT (3.88%):  28.18 EUR",
            TOTAL="TOTAL : 734.33 EUR",
            GSTIN_SELLER="(GSTIN: 12345670 00070007",  # an ID, not a tax amount
        )
    )
    assert inv.buyer.name == "Denise Perez"
    assert inv.buyer.address == "16424 Timothy Mission, Markville, AK 58294 US"
    assert inv.supplier.address == "16424 Timothy Mission, Markville, AK 58294 US"
    assert inv.invoice_date == date(2008, 3, 20)
    assert inv.due_date == date(2016, 10, 16)
    assert (inv.subtotal, inv.discount, inv.tax, inv.total) == (
        Decimal("725.30"), Decimal("13.42"), Decimal("28.18"), Decimal("734.33")
    )
    assert inv.currency == "EUR"
    assert inv.line_items == []


def test_bill_to_wins_over_buyer_and_name_on_next_line():
    inv = convert(
        _ann(
            BUYER="Bill to:Jessica Acevedo\n28713 Hart Fort",
            BILL_TO="BILL_TO:\nJoseph Wagner\n8712 Lopez Junction\nTel:+(810)120-0605",
            SEND_TO="SHIP_TO:\nSomeone Else\n1 Road",
        )
    )
    assert inv.buyer.name == "Joseph Wagner"
    assert inv.buyer.address == "8712 Lopez Junction"


def test_number_dollar_and_gst():
    inv = convert(
        _ann(
            NUMBER="Invoice number INV/83-35/489",
            SUB_TOTAL="SUB_TOTAL : 645.92  $",
            **{"GST(7%)": "GST(7%) : 45.21"},
        )
    )
    assert inv.invoice_number == "INV/83-35/489"
    assert inv.tax == Decimal("45.21")
    assert inv.currency is None  # "$" alone is ambiguous


def test_several_tax_lines_leave_tax_empty_and_amount_due_is_total():
    inv = convert(
        _ann(
            TAX="TAX:VAT (5.99%):  14.42 $",
            AMOUNT_DUE="AMOUNT_DUE : 1141.74 USD",
            **{"GST(18%)": "GST(18%) : 43.35"},
        )
    )
    assert inv.tax is None
    assert inv.total == Decimal("1141.74")


def test_unknown_label_is_an_error():
    with pytest.raises(ValueError):
        convert(_ann(NUMBER="Ref 12345"))
