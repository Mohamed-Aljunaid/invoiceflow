# Baseline error analysis

Run: `gemini-3.5-flash-lite`, single extraction call, no validation or retry (Phase 3 pipeline).
Scores and the full error list are in [baseline.md](baseline.md). Date: 2026-11-26.

## Scores

| Set | Files | Precision | Recall | F1 |
|---|---|---|---|---|
| FATURA | 100 | 0.926 | 0.983 | 0.954 |
| SROIE (4 fields) | 50 | 0.905 | 0.905 | 0.905 |
| Own set | 20 | 1.000 | 1.000 | 1.000 |
| Own set, line items (row exact) | 120 rows | 1.000 | 1.000 | 1.000 |

No extraction failed: every answer fitted the schema after normalisation. Every date,
subtotal and discount was correct; across 170 files there was one wrong total (a copied
subtotal, see below).

## FATURA: 65 errors

Every FATURA error is a value the model gave where the ground truth has none or a different
one (65 false positives; 14 of them also count as false negatives).

| Cause | Errors | Kind |
|---|---|---|
| Bare `$` reported as `USD` (schema says a bare `$` is ambiguous, so null) | 26 | rule not followed |
| Only a SHIP_TO party is printed; model reports it as the buyer (ground truth: buyer is the bill-to party only) | 18 | rule not followed |
| Template 49 prints two parties labelled as buyer; model picked the other one | 4 | ambiguous ground truth |
| Several tax lines (VAT + GST) printed; model gave one of them (ground truth: null) | 2 | rule not followed |
| PO number taken as the invoice number when no invoice number is printed | 4 | model error |
| Logo text ("SIMPDEHY") taken as the supplier name; name then put in the address | 3 | model error |
| Only a subtotal printed; model copied it into `total` as well | 1 | model error |
| Characters dropped or misread in addresses: `58294`→`5894`, `66636`→`6636`, `77562`→`7562`, `23979`→`2379`, `Brianchester`→`Bianchester`, `Margarettown`→`Marerettown`, `Patriciashire`→`Patricianshire` | 7 | reading error |

In total: **46 errors (71%) are definition rules** from [schema.md](../../schema/schema.md) that the model
does not follow (currency, ship-to, several tax lines), 4 are an ambiguous ground truth,
8 are model errors and 7 are reading errors. The reading errors share a pattern: a repeated
or similar character is dropped. FATURA images are only 595×841 px and are not enlarged by
ingestion, so small print is a likely cause.

## SROIE: 19 errors

| Cause | Errors | Kind |
|---|---|---|
| Label error, model correct: `PARINDUSTRIAN` (x2), `RSTORAN`, a phrase repeated twice in the label but printed once | 4 | bad label |
| Punctuation only: the receipt prints a full stop (e.g. `KUALA LUMPUR.`) and the model drops it | 6 | strict match |
| Store or brand name in the address (`PAGOH REST AND SERVICE AREA, LOT R1…`) | 3 | model error |
| Brand name instead of the registered company name (`MYDIN` vs `TRI SHAAS SDN BHD`) | 3 | ambiguous definition |
| Registration number kept in the name (`99 SPEED MART S/B (519537-X)`) | 1 | model error |
| Misread characters: `U5`→`US`, `BAKERIES`→`BAKORIES` | 2 | reading error |

Only 6 of 19 are clear model errors (wrong content or misread text). Checked by eye on the
images: the repeated phrase (X51008114284) and the full stop (X51005663324).

## Own set: no errors

The generated invoices are clean, digital and well printed, so they are too easy to tell the
pipeline apart from a perfect one. The 100% shows that line items, multi-page PDFs, European
number formats and currencies work end to end; it does not measure quality on real invoices.

## What this means for the next phases

1. **Definition rules are the biggest lever on FATURA.** The currency, ship-to and multi-tax
   rules account for 46 of 65 errors, and the PO-number rule for 4 more. Options: state these rules more strongly in the
   prompt, or decide some rules are wrong (e.g. a bare `$` on US-style invoices). This is a
   choice about definitions, not model quality, and should be made deliberately.
2. **The Phase 5 validator cannot catch most of these.** A wrong buyer or currency breaks no
   arithmetic. The copied total does: `subtotal + tax = total` would fail only if tax were
   printed, so here it passes. Expect self-correction to help less on FATURA than the error
   count suggests.
3. **Small images cause dropped characters.** Enlarging small pages before sending (e.g. to
   1600 px) is a cheap experiment.
4. **SROIE scores understate the model.** 4 of 19 errors are bad labels and 6 are a missing
   full stop. Counting the 4 bad labels as correct gives F1 0.925.
5. **The own set needs harder cases** (real invoices, heavier photo damage) before it can
   measure line-item quality.
