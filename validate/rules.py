"""Rule checks on an extracted invoice. All arithmetic is done here, never by the model.

Each failed check is an Issue: which check, which fields, and a message with the numbers,
written so it can be sent back to the model in a retry and shown on the review screen.

Two receipt conventions are accepted, because they caused most false alarms on the SROIE
subset (2026-11-26, tuned on the same 50 receipts): line amounts that already include tax,
and a total rounded to the nearest 0.05 (cash rounding).
"""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from schema import Invoice

TOLERANCE = Decimal("0.01")  # per-line rounding on printed invoices
REQUIRED = ["supplier.name", "invoice_date", "total"]
EARLIEST_DATE = date(1980, 1, 1)


@dataclass(frozen=True)
class Issue:
    check: str
    fields: tuple[str, ...]
    message: str


def _close(a: Decimal, b: Decimal) -> bool:
    return abs(a - b) <= TOLERANCE


def _close_or_cash_rounded(expected: Decimal, total: Decimal) -> bool:
    """Equal, or the total is the expected amount rounded to the nearest 0.05 (cash rounding,
    e.g. Malaysia: 13.78 is paid as 13.80)."""
    return _close(expected, total) or (total % Decimal("0.05") == 0 and abs(expected - total) <= Decimal("0.025"))


def _tax_rate(inv: Invoice) -> Decimal | None:
    """Tax as a share of the taxed amount, when both are printed (for tax-inclusive line amounts)."""
    if inv.tax is None or not inv.subtotal:
        return None
    return inv.tax / (inv.subtotal - (inv.discount or Decimal("0")))


def check_required(inv: Invoice) -> list[Issue]:
    values = {"supplier.name": inv.supplier.name, "invoice_date": inv.invoice_date, "total": inv.total}
    return [
        Issue("required", (f,), f"{f} is missing. Look for it again; leave it null only if it is not printed.")
        for f in REQUIRED if values[f] is None
    ]


def check_line_math(inv: Invoice) -> list[Issue]:
    rate = _tax_rate(inv)
    issues = []
    for i, li in enumerate(inv.line_items):
        if None in (li.quantity, li.unit_price, li.line_total):
            continue
        expected = (li.quantity * li.unit_price).quantize(Decimal("0.01"), ROUND_HALF_UP)
        with_tax = expected * (1 + rate) if rate is not None else None  # line amount includes tax
        if not _close(expected, li.line_total) and not (with_tax is not None and _close(with_tax, li.line_total)):
            issues.append(Issue(
                "line_math",
                (f"line_items.{i}.quantity", f"line_items.{i}.unit_price", f"line_items.{i}.line_total"),
                f"Line {i + 1} ({li.description!r}): quantity {li.quantity} x unit price {li.unit_price} "
                f"= {expected}, but line total is {li.line_total}. Re-read these three numbers.",
            ))
    return issues


def check_lines_sum(inv: Invoice) -> list[Issue]:
    totals = [li.line_total for li in inv.line_items]
    if not totals or None in totals:
        return []
    lines = sum(totals, Decimal("0"))
    if inv.subtotal is not None:
        target, name = inv.subtotal, "subtotal"
        if inv.tax is not None and _close(lines, inv.subtotal + inv.tax):
            return []  # line amounts include tax (common on receipts)
    elif inv.total is not None and inv.tax is None and inv.discount is None:
        target, name = inv.total, "total"  # only a total is printed
    else:
        return []
    if _close(lines, target) or (name == "total" and _close_or_cash_rounded(lines, target)):
        return []
    return [Issue(
        "lines_sum",
        ("line_items", name),
        f"The {len(totals)} line totals add up to {lines}, but {name} is {target}. "
        f"Check for a missed or extra row and re-read the line totals and the {name}.",
    )]


def check_totals(inv: Invoice) -> list[Issue]:
    if inv.subtotal is None or inv.total is None:
        return []
    discount, tax = inv.discount or Decimal("0"), inv.tax or Decimal("0")
    expected = inv.subtotal - discount + tax
    if _close_or_cash_rounded(expected, inv.total):
        return []
    if inv.tax is not None and _close(inv.subtotal - discount, inv.total):
        return []  # tax already included in the prices ("price inclusive of GST")
    return [Issue(
        "totals",
        ("subtotal", "discount", "tax", "total"),
        f"subtotal {inv.subtotal} - discount {discount} + tax {tax} = {expected}, but total is {inv.total}. "
        "Re-read the subtotal, discount, tax and total.",
    )]


def check_dates(inv: Invoice, today: date | None = None) -> list[Issue]:
    today = today or date.today()
    issues = []
    if inv.invoice_date and not EARLIEST_DATE <= inv.invoice_date <= today + timedelta(days=1):
        issues.append(Issue(
            "dates", ("invoice_date",),
            f"invoice_date {inv.invoice_date} is not plausible (in the future or before {EARLIEST_DATE.year}). "
            "Re-read the date and check day/month order.",
        ))
    if inv.invoice_date and inv.due_date and inv.due_date < inv.invoice_date:
        issues.append(Issue(
            "dates", ("invoice_date", "due_date"),
            f"due_date {inv.due_date} is before invoice_date {inv.invoice_date}. "
            "Re-read both dates and check day/month order.",
        ))
    return issues


CHECKS = [check_required, check_line_math, check_lines_sum, check_totals, check_dates]


def validate(inv: Invoice) -> list[Issue]:
    """All issues found on the invoice; an empty list means every check passed."""
    return [issue for check in CHECKS for issue in check(inv)]
