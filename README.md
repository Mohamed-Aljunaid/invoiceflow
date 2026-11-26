# InvoiceFlow Extraction Agent

Turns invoices (PDFs and photos) into structured, validated data, with a human review screen and Excel export. Evaluated with strict field-level scoring on FATURA, SROIE and a hand-labelled set.

> Work in progress. See `PLAN.md` for the build plan.

## Status

- [x] Phase 1 – Setup: uv project (Python 3.11), folder skeleton, smoke tests.
- [ ] Phase 2 – Schema and data

## Results

Scores will be added here after the evaluation phase.

## Run locally

Requirements: [uv](https://docs.astral.sh/uv/). On a machine with a full C: drive, first point the caches to another drive (see `setup_e_drive.ps1`).

```powershell
uv sync                 # create .venv and install dependencies
copy .env.example .env  # then fill in GEMINI_API_KEY
uv run pytest           # run the tests
```
