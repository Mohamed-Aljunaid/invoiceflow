# InvoiceFlow Extraction Agent – Project Plan

This document is a build plan meant to be handed to Claude Code. Work one step at a time, in order. Test, commit and push after every step.

## 1. Project overview

An agent that reads invoices (PDFs and photos) and turns them into clean, structured data: supplier, buyer, invoice number, dates, line items, tax and totals. The data is validated in code, low-confidence results go to a human review screen, and approved invoices can be exported to Excel.

Key selling points for the portfolio:

- Measured quality with strict, field-level scoring: a total that is off by one digit counts as wrong.
- Tested on three sets: FATURA (synthetic invoices, many layouts), SROIE (real photographed receipts), and a small hand-labelled set for line items.
- Validation and self-correction: arithmetic and format checks, a retry with the error message, and human review when checks still fail.
- Model-agnostic: Gemini by default (it reads images and PDFs directly), with Claude and OpenAI as drop-in options.

## 2. Environment and constraints (must follow)

- OS: Windows. 8 GB RAM. No GPU. Everything runs on CPU.
- The C: drive is full. The project and ALL caches live on E:. Project root: `E:\projects\invoiceflow`.
- Use the same cache environment variables as the other projects: `UV_CACHE_DIR`, `UV_PYTHON_INSTALL_DIR`, `HF_HOME`, `npm_config_cache`, `TEMP`/`TMP`, all pointing to folders under `E:\cache` (run `E:\projects\setup_e_drive.ps1`).
- The developer is in Sudan. Prefer open-source, locally-run tools, with a local fallback for every online service.
- Default LLM: Gemini (free tier). Throttle requests, retry with backoff, and cache extraction results per file so the same invoice is never sent twice.
- Images can be large: resize and compress before sending, and process one file at a time.

## 3. Tech stack

- Python environment and packages: uv
- Backend: FastAPI
- Frontend: React (Vite + TypeScript)
- Extraction: Gemini vision with structured output (JSON schema)
- Schema and validation: Pydantic models
- PDF and image handling: PyMuPDF and Pillow
- Optional local OCR fallback: Tesseract (only if needed)
- Orchestration: LangGraph (extract → validate → retry → human review)
- Storage: SQLite on E:
- Export: openpyxl (Excel) and CSV
- Tracing: LangSmith, with Arize Phoenix or Langfuse as a local fallback
- Config: `.env` plus pydantic-settings

## 4. Architecture

- `schema/` – Pydantic models for an invoice and its line items, plus a written definition of each field.
- `ingest/` – loads PDFs and images, converts PDF pages to images, resizes and normalises.
- `llm/` – provider interface: `GeminiProvider` (default), `AnthropicProvider`, `OpenAIProvider`, chosen with `LLM_PROVIDER`.
- `extract/` – prompt and structured-output call that fills the schema.
- `validate/` – rule checks: line items sum to subtotal, subtotal + tax = total, valid dates, due date after invoice date, required fields present.
- `agent/` – the LangGraph graph.
- `eval/` – dataset converters, scoring and reports.
- `api/` – FastAPI app. `frontend/` – React app.

## 5. Build phases

### Phase 1 – Setup

- **Step 1.1:** set the E: cache variables, create the project with `uv init`, folder structure, `.env.example`, `.gitignore`, README skeleton.
- **Step 1.2:** initialise Git, create the GitHub repo, push the first commit.
- Done when: the project runs on E:, nothing was written to C:, and the repo is on GitHub.

### Phase 2 – Schema and data

- **Step 2.1:** define the invoice schema with Pydantic, and write `schema/schema.md` explaining each field (for example, whether a line total is before or after tax).
- **Step 2.2:** download FATURA and write a converter from its annotations to the schema. Check carefully how its labels map to fields.
- **Step 2.3:** download SROIE and convert its four fields (company, date, address, total).
- **Step 2.4:** create a small hand-labelled set of about 20 invoices with line items (sample or generated invoices), stored as images plus JSON answers.
- **Step 2.5:** choose small test subsets (for example 100 FATURA, 50 SROIE, 20 own) as a config setting. Keep all data out of Git.
- Done when: every test file has a matching ground-truth JSON that passes schema validation.

### Phase 3 – Baseline extraction

- **Step 3.1:** provider interface with image input and structured JSON output for Gemini; stubs for Claude and OpenAI.
- **Step 3.2:** ingestion: PDF to images, resizing, multi-page handling.
- **Step 3.3:** extraction prompt plus schema; parse the result into the Pydantic model.
- **Step 3.4:** normalisation: dates to ISO format, amounts to decimals, currency codes, trimmed text.
- **Step 3.5:** a command-line tool that extracts one file and prints the JSON.
- Done when: the tool extracts correct-looking data from a few sample invoices.

### Phase 4 – Evaluation (baseline)

- **Step 4.1:** scoring script with strict exact match per field after normalisation, reporting precision, recall and F1 per field and overall.
- **Step 4.2:** separate scores for FATURA, SROIE and the own set; line-item scoring only on the own set.
- **Step 4.3:** save results and the worst errors in `eval/reports/`, with a short error analysis.
- Put baseline scores in the README.

### Phase 5 – Validation and self-correction agent

- **Step 5.1:** rule checks in `validate/` with unit tests.
- **Step 5.2:** LangGraph graph: extract → validate → if checks fail, retry with the error messages (maximum 2 retries) → finish.
- **Step 5.3:** a confidence status per invoice: approved automatically, or sent to human review when checks still fail.
- **Step 5.4:** re-run the evaluation and compare with the baseline in the README, including how many invoices were sent to review.

### Phase 6 – API and frontend

- **Step 6.1:** FastAPI endpoints: `POST /invoices` (upload), `GET /invoices`, `GET /invoices/{id}`, `PUT /invoices/{id}` (corrections), `POST /invoices/{id}/approve`, `GET /export` (Excel or CSV), `GET /health`. Add CORS and tests.
- **Step 6.2:** React app with Vite + TypeScript, npm cache on E:.
- **Step 6.3:** upload screen and a list of invoices with their status.
- **Step 6.4:** review screen: the invoice image on one side, editable fields on the other, failed checks highlighted.
- **Step 6.5:** export button for approved invoices.
- Done when: the full flow works locally in the browser.

### Phase 7 – Tracing and monitoring

- LangSmith tracing for every extraction, optional via env var, with Phoenix or Langfuse as a local fallback.
- Log latency, token usage, retries, validation failures and review rate.

### Phase 8 – Packaging and deployment (optional, last)

- Everything runs locally with one command per service, documented in the README.
- A short demo video, screenshots, and the score tables in the README.
- Optional: Podman or Docker Engine, and free hosting such as Hugging Face Spaces, if available from Sudan.

## 6. Rules for Claude Code

- Follow the phases in order. Work on one step at a time.
- After every step: run the tests, commit with a clear message (for example `phase-3.4: normalise dates and amounts`), and push to GitHub. Tag the end of each phase (for example `phase-3-done`) and push the tag.
- If a step fails or is unclear, stop and ask instead of guessing.
- Keep everything on E:. Never write caches, models or data to C:.
- Never trust the model's arithmetic: all calculations and checks happen in Python.
- Keep the LLM provider swappable. No provider-specific code outside `llm/`.
- Never commit API keys, `.env`, datasets, uploaded invoices or databases.
- Simple, readable code with short docstrings and tests. Update the README after each phase.
