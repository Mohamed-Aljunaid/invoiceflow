# Evaluation report: agent_own_hard

Model: `gemini/gemini-3.5-flash-lite`, agent (max 2 retries). Date: 2026-12-17.

# Scores

## own: 20 files, 0 extraction errors

| Field | Precision | Recall | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| supplier.name | 1.000 | 1.000 | 1.000 | 20 | 0 | 0 |
| supplier.address | 1.000 | 1.000 | 1.000 | 20 | 0 | 0 |
| buyer.name | 1.000 | 1.000 | 1.000 | 20 | 0 | 0 |
| buyer.address | 1.000 | 1.000 | 1.000 | 16 | 0 | 0 |
| invoice_number | 1.000 | 1.000 | 1.000 | 20 | 0 | 0 |
| invoice_date | 1.000 | 1.000 | 1.000 | 20 | 0 | 0 |
| due_date | 1.000 | 1.000 | 1.000 | 14 | 0 | 0 |
| currency | 0.800 | 1.000 | 0.889 | 16 | 4 | 0 |
| subtotal | 1.000 | 1.000 | 1.000 | 14 | 0 | 0 |
| discount | 1.000 | 1.000 | 1.000 | 3 | 0 | 0 |
| tax | 1.000 | 1.000 | 1.000 | 14 | 0 | 0 |
| total | 1.000 | 1.000 | 1.000 | 20 | 0 | 0 |
| **overall** | 0.980 | 1.000 | 0.990 | 197 | 4 | 0 |

### Line items

| Field | Precision | Recall | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| line_items.description | 1.000 | 1.000 | 1.000 | 135 | 0 | 0 |
| line_items.quantity | 1.000 | 1.000 | 1.000 | 135 | 0 | 0 |
| line_items.unit_price | 1.000 | 1.000 | 1.000 | 135 | 0 | 0 |
| line_items.line_total | 1.000 | 1.000 | 1.000 | 135 | 0 | 0 |
| **overall** | 1.000 | 1.000 | 1.000 | 540 | 0 | 0 |
| row exact | 1.000 | 1.000 | 1.000 | 135 | 0 | 0 |

### Agent

| Files | Approved | Needs review | Review rate | Requests | Approved but wrong | Wrong files sent to review |
|---|---|---|---|---|---|---|
| 20 | 20 | 0 | 0% | 20 | 4 | 0 of 4 |

# Errors

## own

### Files with the most errors

| File | Wrong fields |
|---|---|
| own_03.pdf | 1 |
| own_08.pdf | 1 |
| own_13.jpg | 1 |
| own_18.jpg | 1 |

### Errors by field

#### currency (4)

| File | Predicted | True |
|---|---|---|
| own_03.pdf | USD | None |
| own_08.pdf | USD | None |
| own_13.jpg | USD | None |
| own_18.jpg | USD | None |
