"""Tests for the SROIE converter, using label values copied from real receipts."""

from datetime import date
from decimal import Decimal

import pytest

from eval.sroie import convert, parse_date, parse_total


@pytest.mark.parametrize(
    "text, expected",
    [
        ("25/12/2018", date(2018, 12, 25)),
        ("05/03/18", date(2018, 3, 5)),  # day-first
        ("12/28/2017", date(2017, 12, 28)),  # month-first only when day-first is impossible
        ("01-03-18", date(2018, 3, 1)),
        ("11.02.18", date(2018, 2, 11)),
        ("2018-03-23", date(2018, 3, 23)),
        ("2018/02/22", date(2018, 2, 22)),
        ("05 MAY 18", date(2018, 5, 5)),
        ("01-NOV-2017", date(2017, 11, 1)),
        ("02/JAN/2017", date(2017, 1, 2)),
        ("OCT 3, 2016", date(2016, 10, 3)),
        ("(06/12/2016)", date(2016, 12, 6)),
        ("20180428", date(2018, 4, 28)),
        ("25032018", date(2018, 3, 25)),
    ],
)
def test_parse_date(text, expected):
    assert parse_date(text) == expected


@pytest.mark.parametrize(
    "text, expected",
    [("12.00", "12.00"), ("RM 12.50", "12.50"), ("RM1.00", "1.00"), ("$7.60", "7.60"),
     ("1,007.50", "1007.50"), ("-1.73", "-1.73"), ("", None)],
)
def test_parse_total(text, expected):
    assert parse_total(text) == (Decimal(expected) if expected else None)


def test_bad_values_raise():
    with pytest.raises(ValueError):
        parse_date("yesterday")
    with pytest.raises(ValueError):
        parse_total("about ten")


def test_convert_sample():
    inv = convert(
        {
            "company": "UNIHAKKA INTERNATIONAL SDN BHD",
            "date": "22 MAR 2018",
            "address": "12, JALAN TAMPOI 7/4,KAWASAN PERINDUSTRIAN TAMPOI,81200 JOHOR BAHRU,JOHOR",
            "total": "$7.60",
        }
    )
    assert inv.supplier.name == "UNIHAKKA INTERNATIONAL SDN BHD"
    assert inv.invoice_date == date(2018, 3, 22)
    assert inv.total == Decimal("7.60")
    assert inv.currency is None  # not labelled in SROIE
