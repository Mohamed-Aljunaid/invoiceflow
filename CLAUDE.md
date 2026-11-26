# InvoiceFlow Extraction Agent – instructions for Claude Code

The full plan is in `PLAN.md`. Read it before doing anything.

## How to work

- Do one step at a time, in the order of PLAN.md. Do only the step or phase the user asks for.
- After every step: run the tests, commit with a clear message (for example `phase-2.3: short description`), and push to GitHub.
- At the end of each phase, tag the commit (for example `phase-2-done`) and push the tag.
- If a step fails or is unclear, stop and ask. Do not guess.
- After each phase, update the Progress section below and the README.

## Machine constraints (must follow)

- Windows, 8 GB RAM, no GPU. Keep memory use low and run everything on CPU.
- The C: drive is full. Everything stays in this folder on E:, and all caches go to `E:\cache` (see `E:\projects\setup_e_drive.ps1`). Check each library's default cache path.
- The developer is in Sudan. Some services may be blocked. Prefer open-source, local tools with a local fallback.
- Default LLM is Gemini on the free tier: throttle, retry with backoff, and cache responses.

## Code rules

- Use uv for everything: `uv add <package>`, `uv run <command>`. No pip, no global installs.
- Backend: FastAPI. Frontend: React with Vite + TypeScript in `frontend/`.
- Keep the LLM provider swappable. No provider-specific code outside `llm/`.
- Never commit API keys, `.env`, datasets, models, indexes or databases.
- Simple, readable code with short docstrings and tests in `tests/`.
- Datasets, uploads and the database live in `data/` (ignored by Git).
- Never trust the model's arithmetic: all calculations and checks happen in Python.

## Progress

- [x] Phase 1 – Setup: uv project (Python 3.11 from `E:\uv\python`), smoke tests, private repo https://github.com/Mohamed-Aljunaid/invoiceflow
- [x] Phase 2 – Schema and data: schema in `schema/`, converters and subsets in `eval/`, data in `data/` (see README "Test data"). Settings in `config.py`.
- [x] Phase 3 – Baseline extraction: `ingest/`, `llm/` (Gemini, model `gemini-3.5-flash-lite`), `extract/` (prompt = rules + schema.md, normalisation), CLI `python -m extract <file>`.
- [ ] Phase 4 – Evaluation (next: Step 4.1, scoring script)
  - Notes from the Phase 3 spot check (2 FATURA, 2 SROIE): text scoring must ignore case, commas and spacing (SROIE labels are all caps; models join address lines without commas). Seen model errors: PO number taken as invoice number, bare "$" mapped to USD, a dropped digit in a postcode on a 595 px FATURA image. Not fixed on purpose: those files are test data.
