"""Convert FATURA annotations (Original_Format JSON) into our Invoice schema.

FATURA stores each field as the printed text with its label attached, for example
"TOTAL : 734.33 EUR" or "Bill to:Denise Perez\\n16424 Timothy Mission...". We strip the
labels and keep only what is printed; unknown text formats raise ValueError, never guess.

FATURA has no per-row labels for the item table, so line_items stays empty and
line items must not be scored on this dataset.

Known data quirks (measured on all 10,000 files, 2026-11-26): the printed totals are not
consistent (subtotal - discount + tax = total holds on 8 of 5,997 invoices), and the due
date is before the invoice date on about half. Use FATURA to score field extraction only,
not to evaluate the arithmetic and date checks in validate/.

Usage: uv run python -m eval.fatura <Original_Format dir> <output dir>
"""

import json
import re
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from schema import Invoice

_AMOUNT = re.compile(r"(\d+(?:\.\d+)?)\s*(EUR|USD|\$)?\s*$")
_DATE = re.compile(r"(\d{2}-[A-Za-z]{3}-\d{4})")
_NUMBER_LABEL = re.compile(r"^invoice\s*(?:#|id|number)\s*", re.IGNORECASE)
_BUYER_LABEL = re.compile(r"^(?:bill[ _]to|buyer)\s*:\s*", re.IGNORECASE)
_CONTACT = re.compile(r"^(?:tel|email|site)\s*:", re.IGNORECASE)
_CURRENCY = {"EUR": "EUR", "USD": "USD", "$": None}  # "$" alone is ambiguous (schema.md)


def _text(ann: dict, key: str) -> str | None:
    """Printed text of a labelled field, or None when the field is not on the invoice."""
    field = ann.get(key)
    return field["text"].strip() if isinstance(field, dict) and "text" in field else None


def _amount(text: str) -> tuple[Decimal, str | None]:
    """Parse 'TOTAL : 734.33 EUR' into (Decimal('734.33'), 'EUR')."""
    m = _AMOUNT.search(text)
    if not m:
        raise ValueError(f"no amount in {text!r}")
    return Decimal(m.group(1)), m.group(2)


def _date(text: str):
    m = _DATE.search(text)
    if not m:
        raise ValueError(f"no date in {text!r}")
    return datetime.strptime(m.group(1), "%d-%b-%Y").date()


def _party(text: str) -> dict:
    """Split 'Bill to:Name\\naddress lines\\nTel:...' into name and address."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not _BUYER_LABEL.match(lines[0]):
        raise ValueError(f"unknown buyer label in {text!r}")
    first = _BUYER_LABEL.sub("", lines[0])
    rest = lines[1:]
    name = first or rest.pop(0)
    address = [ln for ln in rest if not _CONTACT.match(ln)]
    return {"name": name, "address": ", ".join(address) or None}


def convert(ann: dict) -> Invoice:
    """Map one FATURA annotation dict to an Invoice."""
    data: dict = {"supplier": {}, "buyer": {}}
    currencies = set()

    if t := _text(ann, "SELLER_NAME"):
        data["supplier"]["name"] = t
    if t := _text(ann, "SELLER_ADDRESS"):
        if not t.startswith("Address:"):
            raise ValueError(f"unknown address label in {t!r}")
        data["supplier"]["address"] = ", ".join(
            ln.strip() for ln in t.removeprefix("Address:").splitlines() if ln.strip()
        )

    # Buyer is the bill-to party; SEND_TO (ship-to) is ignored on purpose.
    if t := _text(ann, "BILL_TO") or _text(ann, "BUYER"):
        data["buyer"] = _party(t)

    if t := _text(ann, "NUMBER"):
        if not _NUMBER_LABEL.match(t):
            raise ValueError(f"unknown invoice number label in {t!r}")
        data["invoice_number"] = _NUMBER_LABEL.sub("", t)
    if t := _text(ann, "DATE"):
        data["invoice_date"] = _date(t)
    if t := _text(ann, "DUE_DATE"):
        data["due_date"] = _date(t)

    for field, keys in {
        "subtotal": ["SUB_TOTAL"],
        "discount": ["DISCOUNT"],
        "total": ["TOTAL", "AMOUNT_DUE"],  # some templates only print "Amount due"
    }.items():
        if t := next((x for k in keys if (x := _text(ann, k))), None):
            data[field], cur = _amount(t)
            currencies.add(cur)

    # Tax: only when exactly one tax line is printed. Several lines (VAT + GST,
    # or GST at several rates) have no printed sum, so tax stays empty (schema.md).
    tax_lines = [t for k in ann if (k == "TAX" or k.startswith("GST(")) and (t := _text(ann, k))]
    if len(tax_lines) == 1:
        data["tax"], cur = _amount(tax_lines[0])
        currencies.add(cur)

    currencies.discard(None)
    if len(currencies) > 1:
        raise ValueError(f"mixed currencies {currencies}")
    if currencies:
        data["currency"] = _CURRENCY[currencies.pop()]

    return Invoice.model_validate(data)


def main(src: Path, dst: Path) -> None:
    """Convert every annotation in src, write <stem>.json to dst, report failures."""
    dst.mkdir(parents=True, exist_ok=True)
    files = sorted(src.glob("*.json"))
    errors = []
    for f in files:
        try:
            inv = convert(json.loads(f.read_text(encoding="utf-8")))
        except ValueError as e:  # includes pydantic ValidationError
            errors.append(f"{f.name}: {e}")
            continue
        (dst / f.name).write_text(inv.model_dump_json(indent=2), encoding="utf-8")
    print(f"converted {len(files) - len(errors)}/{len(files)}")
    for e in errors[:20]:
        print("  FAIL", e)
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
