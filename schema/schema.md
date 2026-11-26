# Invoice schema

The models are in `schema/invoice.py`. This file says what each field means, so that ground truth, prompts and scoring all use the same definitions.

## General rules

- **All fields are optional.** Leave a field empty (`null`) when it is not printed on the invoice. Never guess or calculate a value that is not printed. Some datasets only label a few fields (SROIE labels four). Checking that required fields are present happens in `validate/`.
- **Unknown keys are rejected.** A misspelled key in a ground-truth JSON is an error, not silently ignored.
- **Amounts** are decimals (never floats), written without thousands separators or currency symbols, for example `"1234.50"`. Amounts are positive, including `discount`.
- **Dates** use ISO format `YYYY-MM-DD`.
- **Text** is copied as printed, with surrounding whitespace trimmed. Multi-line addresses are joined with `", "`.
- **Arithmetic** is never filled in from other fields. If the invoice does not print a subtotal, `subtotal` stays empty even when it could be computed.

## Invoice

| Field | Type | Meaning |
|---|---|---|
| `supplier.name` | text | The business that issued the invoice and is being paid (seller, vendor; "company" in SROIE). |
| `supplier.address` | text | The supplier's postal address. |
| `buyer.name` | text | The customer the invoice is addressed to ("Bill to"). Not the "Ship to" party if the two differ. |
| `buyer.address` | text | The buyer's billing address. |
| `invoice_number` | text | The invoice or receipt number as printed, including letters, dashes and leading zeros. Kept as text, never as a number. |
| `invoice_date` | date | The date the invoice was issued. On receipts, the transaction date. |
| `due_date` | date | The date payment is due. Empty if only payment terms are printed (for example "Net 30"); it is not calculated from the terms. |
| `currency` | 3-letter code | ISO 4217 code in capitals, for example `USD`, `EUR`, `MYR`. Empty if the invoice shows no currency. A symbol is mapped to a code only when it is unambiguous ("€" is EUR, "$" alone is not USD). |
| `line_items` | list | The rows of the item table, in printed order. Empty list if there is no item table. |
| `subtotal` | amount | Total of the line items **before** tax and before the invoice-level discount, as printed. |
| `discount` | amount | Invoice-level discount, as a positive amount that is subtracted. Discounts printed on single rows belong in that row's `line_total` instead. |
| `tax` | amount | Total tax (VAT, GST, sales tax). When several tax lines are printed, this is their sum as printed on the invoice. If the invoice does not print the sum, leave it empty. |
| `total` | amount | The final amount to pay, **after** tax and discount ("Total", "Amount due", "Grand total"). On receipts with rounding, the rounded amount that was paid. |

The expected relationship, checked later in `validate/` (not enforced by the schema):

```
sum(line_items.line_total) = subtotal
subtotal - discount + tax   = total
invoice_date <= due_date
```

## Line item

| Field | Type | Meaning |
|---|---|---|
| `description` | text | The item or service name as printed. Required for every row. |
| `quantity` | amount | Number of units. Decimals are allowed (for example hours or kilograms). |
| `unit_price` | amount | Price of one unit, **before** tax. |
| `line_total` | amount | Amount for the row, **before** tax and after any discount printed on that row. Normally `quantity × unit_price`. |

If an invoice prints only tax-inclusive line amounts, record them as printed and leave `subtotal` empty, so that the validator does not report a false mismatch.

## Not in the schema (yet)

These are left out on purpose until a dataset or a feature needs them: tax IDs (VAT/GST numbers), shipping charges, ship-to address, payment terms, per-line tax rates, and multiple tax lines.
