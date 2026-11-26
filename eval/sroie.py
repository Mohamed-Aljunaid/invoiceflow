"""Convert SROIE (ICDAR 2019, task 3) labels into our Invoice schema.

Source: the Voxel51/scanned_receipts mirror on Hugging Face (CC-BY-4.0), whose
samples.json holds company, date, address and total as text for each receipt.

SROIE labels only four fields. Every other field is empty because it was not
labelled, not because it is missing from the receipt, so only SCORED_FIELDS may
be scored on this dataset.

Dates are day-first (Malaysian receipts); month-first is used only when day-first
is impossible (e.g. 12/28/2017). Measured on all 712 labels: 381 dates are only
valid day-first, 2 only month-first.

Usage: uv run python -m eval.sroie <samples.json> <output dir>
"""

import json
import re
import sys
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from schema import Invoice

SCORED_FIELDS = ["supplier.name", "supplier.address", "invoice_date", "total"]

# Label fixes, each checked by eye against the receipt image.
CORRECTIONS = {
    "X51005433522": {"total": "8.20"},  # label empty; receipt prints Nett Total $8.20
}

# Tried in order; the first one that gives a real date wins.
_DATE_FORMATS = [
    "%d/%m/%Y", "%d/%m/%y", "%m/%d/%Y",
    "%d-%m-%Y", "%d-%m-%y", "%d.%m.%y", "%Y-%m-%d", "%Y/%m/%d",
    "%d %b %Y", "%d %b %y", "%d-%b-%Y", "%d/%b/%Y", "%b %d, %Y",
    "%Y%m%d", "%d%m%Y",
]


def parse_date(text: str) -> date:
    """Parse a printed SROIE date such as '25/12/2018', '05 MAY 18' or '20180428'."""
    t = text.strip().strip("()")
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(t, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"unknown date format {text!r}")


def parse_total(text: str) -> Decimal | None:
    """Parse 'RM 12.50', '$7.60' or '1,007.50'. Empty text means not labelled."""
    t = re.sub(r"^(RM|\$)\s*", "", text.strip()).replace(",", "")
    if not t:
        return None
    try:
        return Decimal(t)
    except InvalidOperation:
        raise ValueError(f"unknown total format {text!r}") from None


def convert(sample: dict) -> Invoice:
    """Map one SROIE sample (company, date, address, total) to an Invoice."""
    return Invoice.model_validate(
        {
            "supplier": {
                "name": sample.get("company") or None,
                "address": sample.get("address") or None,
            },
            "invoice_date": parse_date(sample["date"]) if sample.get("date") else None,
            "total": parse_total(sample.get("total") or ""),
        }
    )


def main(src: Path, dst: Path) -> None:
    """Convert every sample in samples.json, write <image stem>.json to dst."""
    dst.mkdir(parents=True, exist_ok=True)
    samples = json.loads(src.read_text(encoding="utf-8"))["samples"]
    errors = []
    for s in samples:
        stem = Path(s["filepath"]).stem
        try:
            inv = convert({**s, **CORRECTIONS.get(stem, {})})
        except ValueError as e:  # includes pydantic ValidationError
            errors.append(f"{stem}: {e}")
            continue
        (dst / f"{stem}.json").write_text(inv.model_dump_json(indent=2), encoding="utf-8")
    print(f"converted {len(samples) - len(errors)}/{len(samples)}")
    for e in errors[:20]:
        print("  FAIL", e)
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
