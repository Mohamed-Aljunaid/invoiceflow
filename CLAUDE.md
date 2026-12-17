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

- [x] Phase 1 – Setup: uv project (Python 3.11 from `E:\uv\python`), smoke tests, repo https://github.com/Mohamed-Aljunaid/invoiceflow (public since 2026-12-17; history scanned for secrets first)
- [x] Phase 2 – Schema and data: schema in `schema/`, converters and subsets in `eval/`, data in `data/` (see README "Test data"). Settings in `config.py`.
- [x] Phase 3 – Baseline extraction: `ingest/`, `llm/` (Gemini, model `gemini-3.5-flash-lite`), `extract/` (prompt = rules + schema.md, normalisation), CLI `python -m extract <file>`.
- [x] Phase 4 – Evaluation: `eval/score.py`, `eval/run.py` (`--report NAME`), baseline in `eval/reports/baseline*.md` (FATURA F1 0.954, SROIE 0.905, own 1.000; harder own set 0.990, all 4 errors "$" read as USD, 2026-12-17). Analysis: most FATURA errors are schema rules the model ignores ($→USD, ship-to as buyer); FATURA images (595 px) cause dropped characters; own set too easy.
- [x] Phase 5 – Validation and self-correction: `validate/` (rule checks), `agent/` (LangGraph, `run_agent` → invoice, issues, attempts, status). Evaluated on SROIE and own only (user's choice). Result: SROIE F1 0.905 → 0.900, 8% sent to review, retries rarely change the answer (temperature 0); checks catch number errors, not text errors. Free tier: 500 requests/day for gemini-3.5-flash-lite.
- [x] Phase 6 – API and frontend: `api/` (FastAPI, SQLite via SQLAlchemy 2; Alembic migrations in `migrations/` run automatically on first use, new ones with `uv run alembic revision --autogenerate`; page images, export), `frontend/` (React + Vite + TS: upload, list, review, export; no router). User confirmed the flow in the browser on 2026-11-27. Since added: delete (list and review screen), duplicate-upload warning (sha256 of the file, 409 unless `allow_duplicate=true`).
- [x] Phase 7 – Tracing and monitoring: `agent/metrics.py` (JSONL log in `data/logs/`, summary CLI, `GET /metrics`), token usage from providers, LangSmith opt-in via `.env` (user chose the JSONL log as the local fallback instead of Phoenix/Langfuse). Page images must never be in the LangGraph state or traced inputs. Tests use a temporary data dir (`tests/conftest.py`).
- [x] Phase 8 – Packaging: FastAPI serves `frontend/dist` (one command), review screen has an address (`#/invoices/<id>`), screenshots in `docs/screenshots/` (made with headless Chrome from a demo DB of cached answers). Not done: demo video (user records it), Docker/Podman (not installed), public hosting (no auth: would expose invoices and the Gemini quota).
