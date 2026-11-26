"""Clean the model's raw answer so it fits the Invoice schema.

Dates become ISO, amounts plain decimals, currencies ISO codes, text trimmed.
A value that cannot be understood is left as it is, so validation fails visibly
instead of the value being silently dropped.
"""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

AMOUNT_FIELDS = {"subtotal", "discount", "tax", "total"}
LINE_NUMBER_FIELDS = {"quantity", "unit_price", "line_total"}
DATE_FIELDS = {"invoice_date", "due_date"}
EMPTY = {"", "null", "none", "n/a", "na", "-", "--", "nil"}

# Tried in order; the first one that gives a real date wins. Day-first before month-first.
DATE_FORMATS = [
    "%d/%m/%Y", "%d/%m/%y", "%m/%d/%Y",
    "%d-%m-%Y", "%d-%m-%y", "%d.%m.%y", "%Y-%m-%d", "%Y/%m/%d",
    "%d %b %Y", "%d %b %y", "%d-%b-%Y", "%d/%b/%Y", "%b %d, %Y",
    "%Y%m%d", "%d%m%Y",
    "%d.%m.%Y", "%d %B %Y", "%B %d, %Y", "%b %d %Y", "%d-%m-%Y %H:%M", "%Y-%m-%dT%H:%M:%S",
]

# shortcut: a fixed list of symbols and names; add entries when real invoices need them.
CURRENCIES = {
    "€": "EUR", "EURO": "EUR", "EUROS": "EUR", "£": "GBP", "US$": "USD", "USD$": "USD",
    "RM": "MYR", "RINGGIT": "MYR", "¥": "JPY", "₹": "INR", "SDG": "SDG", "ج.س": "SDG",
}


def _empty(value) -> bool:
    return value is None or (isinstance(value, str) and value.strip().lower() in EMPTY)


def parse_date(text: str) -> date:
    """Parse a printed date such as '2024-03-01', '25/12/2018', '05 MAY 18' or '20180428'."""
    t = text.strip().strip("()")
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(t, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"unknown date format {text!r}")


def parse_amount(text: str) -> Decimal:
    """Parse '1.234,50 €', 'USD 1,234.50', 'RM 8.20', '1 234,50' or '(12.50)' into a Decimal.

    With both '.' and ',' the last one is the decimal mark. With only commas, a comma
    followed by exactly 3 digits groups thousands; otherwise it is the decimal mark.
    A single dot is always the decimal mark.
    """
    t = text.strip()
    negative = t.startswith("(") and t.endswith(")") or "-" in t
    t = re.sub(r"[^\d.,]", "", t)  # drop currency, spaces, apostrophes, signs
    if not re.search(r"\d", t):
        raise ValueError(f"no number in {text!r}")
    if "," in t and "." in t:
        dec = "," if t.rfind(",") > t.rfind(".") else "."
        t = t.replace("." if dec == "," else ",", "").replace(",", ".")
    elif "," in t:
        t = t.replace(",", "") if re.fullmatch(r"\d{1,3}(,\d{3})+", t) else t.replace(",", ".")
    elif t.count(".") > 1:
        t = t.replace(".", "")  # 1.234.567
    try:
        value = Decimal(t)
    except InvalidOperation:
        raise ValueError(f"not an amount {text!r}") from None
    return -value if negative else value


def normalize_currency(text: str) -> str | None:
    """ISO 4217 code for a code, symbol or name; None when it is ambiguous ('$') or unknown."""
    t = text.strip().upper()
    if t in CURRENCIES:
        return CURRENCIES[t]
    return t if re.fullmatch(r"[A-Z]{3}", t) else None


def _text(value, joiner: str = " "):
    """Trim each line, drop empty lines, join them; empty markers become None."""
    if _empty(value) or not isinstance(value, str):
        return None if _empty(value) else value
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in value.splitlines()]
    return joiner.join(ln for ln in lines if ln) or None


def _convert(value, parser):
    """Apply a parser to a string; keep the original when it cannot be parsed."""
    if _empty(value):
        return None
    if not isinstance(value, str):
        return value
    try:
        return parser(value)
    except ValueError:
        return value  # validation will report it


def normalize(raw: dict) -> dict:
    """Return a cleaned copy of the model's raw answer."""
    out = dict(raw)
    for party in ("supplier", "buyer"):
        if isinstance(raw.get(party), dict):
            p = raw[party]
            out[party] = {**p, "name": _text(p.get("name")), "address": _text(p.get("address"), ", ")}
    out["invoice_number"] = _text(raw.get("invoice_number"))
    for f in DATE_FIELDS & raw.keys():
        out[f] = _convert(raw[f], parse_date)
    for f in AMOUNT_FIELDS & raw.keys():
        out[f] = _convert(raw[f], parse_amount)
    if isinstance(out.get("discount"), Decimal):
        out["discount"] = abs(out["discount"])  # schema.md: discount is a positive amount
    if "currency" in raw:
        out["currency"] = _convert(raw["currency"], normalize_currency)
    if isinstance(raw.get("line_items"), list):
        out["line_items"] = [
            {**li, "description": _text(li.get("description")) or "",
             **{f: _convert(li[f], parse_amount) for f in LINE_NUMBER_FIELDS & li.keys()}}
            if isinstance(li, dict) else li
            for li in raw["line_items"]
        ]
    return out
