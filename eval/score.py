"""Strict field-level scoring: precision, recall and F1 per field and overall.

Per document and field:
- prediction equals ground truth           -> true positive
- prediction given but wrong               -> false positive AND false negative
- prediction given, ground truth empty     -> false positive
- prediction empty, ground truth given     -> false negative
- both empty                               -> not counted

"Equal" after normalisation: amounts and dates must be exactly equal (14.8 == 14.80,
one digit off is wrong), currency codes exactly equal, invoice numbers equal apart
from whitespace, names and addresses equal ignoring case, commas and whitespace
(SROIE labels are all caps; address lines may be joined with or without commas).
"""

import re
from dataclasses import dataclass

from eval.sroie import SCORED_FIELDS as SROIE_FIELDS
from schema import Invoice

TEXT_FIELDS = {"supplier.name", "supplier.address", "buyer.name", "buyer.address"}


def flatten(inv: Invoice | None) -> dict:
    """Scalar fields as {'supplier.name': ..., 'total': ...}; line items are left out."""
    if inv is None:
        return {}
    out = {}
    for key, value in inv.model_dump().items():
        if key == "line_items":
            continue
        if isinstance(value, dict):
            out.update({f"{key}.{k}": v for k, v in value.items()})
        else:
            out[key] = value
    return out


SCALAR_FIELDS = list(flatten(Invoice()))
DATASET_FIELDS = {"fatura": SCALAR_FIELDS, "sroie": SROIE_FIELDS, "own": SCALAR_FIELDS}


def normalise(field: str, value):
    """The form in which a value is compared."""
    if value is None:
        return None
    if field in TEXT_FIELDS:
        return re.sub(r"[\s,]+", " ", value.casefold()).strip() or None
    if field == "invoice_number":
        return re.sub(r"\s+", " ", value).strip() or None
    return value  # Decimal, date and currency codes compare exactly


@dataclass
class Counts:
    tp: int = 0
    fp: int = 0
    fn: int = 0

    def add(self, pred, gt) -> None:
        """Count one comparison of normalised values."""
        if pred is not None and pred == gt:
            self.tp += 1
            return
        if pred is not None:
            self.fp += 1
        if gt is not None:
            self.fn += 1

    def prf(self) -> tuple[float, float, float]:
        """Precision, recall, F1 (0 when undefined)."""
        p = self.tp / (self.tp + self.fp) if self.tp + self.fp else 0.0
        r = self.tp / (self.tp + self.fn) if self.tp + self.fn else 0.0
        return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def score(pairs: list[tuple[Invoice | None, Invoice]], fields: list[str]) -> dict[str, Counts]:
    """Counts per field over (prediction, ground truth) pairs, plus 'overall' (micro)."""
    counts = {f: Counts() for f in fields}
    for pred, gt in pairs:
        p, g = flatten(pred), flatten(gt)
        for f in fields:
            counts[f].add(normalise(f, p.get(f)), normalise(f, g.get(f)))
    counts["overall"] = Counts(*(sum(getattr(c, k) for c in counts.values()) for k in ("tp", "fp", "fn")))
    return counts


def table(counts: dict[str, Counts]) -> str:
    """Markdown table of precision, recall and F1 per field."""
    rows = ["| Field | Precision | Recall | F1 | TP | FP | FN |", "|---|---|---|---|---|---|---|"]
    for field, c in counts.items():
        p, r, f1 = c.prf()
        name = f"**{field}**" if field == "overall" else field
        rows.append(f"| {name} | {p:.3f} | {r:.3f} | {f1:.3f} | {c.tp} | {c.fp} | {c.fn} |")
    return "\n".join(rows)
