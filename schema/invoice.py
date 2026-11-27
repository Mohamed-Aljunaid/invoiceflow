"""Pydantic models for an invoice and its line items. Field meanings: see schema.md."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    """Base model that rejects unknown keys, so typos in ground truth fail loudly."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Party(_Strict):
    """A supplier (seller) or buyer."""

    name: str | None = None
    address: str | None = None


class LineItem(_Strict):
    """One row of the invoice table. Amounts are before tax."""

    description: str
    quantity: Decimal | None = None
    unit_price: Decimal | None = None
    line_total: Decimal | None = None


class Invoice(_Strict):
    """A whole invoice. Every field is optional; required-field checks live in validate/."""

    supplier: Party = Field(default_factory=Party)
    buyer: Party = Field(default_factory=Party)
    invoice_number: str | None = None
    invoice_date: date | None = None
    due_date: date | None = None
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    line_items: list[LineItem] = Field(default_factory=list)
    subtotal: Decimal | None = None
    discount: Decimal | None = None
    tax: Decimal | None = None
    total: Decimal | None = None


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
