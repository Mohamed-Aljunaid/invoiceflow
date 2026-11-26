"""Run extraction over an evaluation subset and print the field scores.

Each prediction is saved to data/eval/<dataset>/predictions/<stem>.json (the invoice,
or {"error": ...}). LLM answers are cached, so a rerun only sends files not yet done.
With --report NAME, scores and every field error are also written to
eval/reports/NAME.md and NAME.json.

With --agent the full agent runs (validate, retry, status) and the report adds the
review rate; "all" then covers sroie and own only.

Usage: uv run python -m eval.run <fatura|sroie|own|all> [--limit N] [--report NAME] [--agent]
"""

import argparse
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from agent import run_agent
from config import settings
from eval.score import DATASET_FIELDS, field_errors, score, score_line_items, table
from eval.subsets import all_subsets
from extract import ExtractionError, extract
from ingest import load_pages
from llm import RetryableError
from schema import Invoice

REPORTS = Path(__file__).parent / "reports"
ERRORS_PER_FIELD = 30  # keep reports readable


def _predict(pages: list[bytes], agent: bool) -> tuple[Invoice | None, dict, dict | None]:
    """(prediction, what to save, agent info). Agent mode runs extract-validate-retry."""
    if agent:
        out = run_agent(pages)
        info = {"status": out["status"].value, "attempts": out["attempts"],
                "issues": [i.message for i in out["issues"]]}
        saved = {"invoice": out["invoice"] and out["invoice"].model_dump(mode="json"), **info}
        return out["invoice"], saved, info
    try:
        pred = extract(pages)
        return pred, pred.model_dump(mode="json"), None
    except ExtractionError as e:
        return None, {"error": str(e), "raw": e.raw}, None


def run(dataset: str, limit: int | None = None, agent: bool = False) -> list[tuple]:
    """Predict every file in the subset; returns (file name, prediction or None, ground truth, agent info)."""
    pairs = all_subsets()[dataset][:limit]
    out_dir = settings.data_dir / "eval" / dataset / ("predictions_agent" if agent else "predictions")
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for i, (file, gt_file) in enumerate(pairs, 1):
        gt = Invoice.model_validate_json(gt_file.read_text(encoding="utf-8"))
        try:
            pred, saved, info = _predict(load_pages(file), agent)
        except RetryableError as e:
            sys.exit(f"stopped at file {i}/{len(pairs)} ({file.name}): {e}\n"
                     "Rate limit or network problem. Rerun later; finished files come from the cache.")
        (out_dir / f"{file.stem}.json").write_text(json.dumps(saved, indent=2, ensure_ascii=False), encoding="utf-8")
        note = "  EXTRACTION ERROR" if pred is None else ""
        note += f"  {info['status']} after {info['attempts']} attempt(s)" if info else ""
        print(f"[{i}/{len(pairs)}] {file.name}{note}", flush=True)
        results.append((file.name, pred, gt, info))
    return results


def _agent_section(results, fields) -> tuple[str, dict]:
    """Review rate, attempts, and whether approval agrees with correctness."""
    rows = [(info["status"] == "approved", info["attempts"], bool(field_errors(p, g, fields)))
            for _, p, g, info in results]
    n = len(rows)
    stats = {
        "files": n,
        "approved": sum(a for a, _, _ in rows),
        "needs_review": sum(not a for a, _, _ in rows),
        "requests": sum(t for _, t, _ in rows),
        "approved_but_wrong": sum(a and e for a, _, e in rows),
        "review_and_wrong": sum(not a and e for a, _, e in rows),
        "files_with_errors": sum(e for _, _, e in rows),
    }
    md = (
        "### Agent\n\n"
        "| Files | Approved | Needs review | Review rate | Requests | Approved but wrong | Wrong files sent to review |\n"
        "|---|---|---|---|---|---|---|\n"
        f"| {n} | {stats['approved']} | {stats['needs_review']} | {stats['needs_review'] / n:.0%} "
        f"| {stats['requests']} | {stats['approved_but_wrong']} "
        f"| {stats['review_and_wrong']} of {stats['files_with_errors']} |"
    )
    return md, stats


def _errors_section(results, fields) -> str:
    """Files with the most errors, then every error grouped by field."""
    errors = [(name, *e) for name, pred, gt, _ in results for e in field_errors(pred, gt, fields)]
    if not errors:
        return "No field errors.\n"
    worst = Counter(name for name, *_ in errors).most_common(10)
    out = ["### Files with the most errors\n", "| File | Wrong fields |", "|---|---|"]
    out += [f"| {name} | {n} |" for name, n in worst]
    out.append("\n### Errors by field\n")
    for field in fields:
        rows = [e for e in errors if e[1] == field]
        if not rows:
            continue
        out += [f"#### {field} ({len(rows)})\n", "| File | Predicted | True |", "|---|---|---|"]
        out += [f"| {n} | {p!s} | {t!s} |".replace("\n", " ") for n, _, p, t in rows[:ERRORS_PER_FIELD]]
        if len(rows) > ERRORS_PER_FIELD:
            out.append(f"\n... and {len(rows) - ERRORS_PER_FIELD} more")
        out.append("")
    return "\n".join(out)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m eval.run", description=__doc__.splitlines()[0])
    parser.add_argument("dataset", choices=[*DATASET_FIELDS, "all"])
    parser.add_argument("--limit", type=int, help="only the first N files per dataset (cheap check)")
    parser.add_argument("--report", help="write eval/reports/REPORT.md and .json")
    parser.add_argument("--agent", action="store_true", help="run the agent (validate and retry) instead of one call")
    args = parser.parse_args()
    if args.dataset != "all":
        datasets = [args.dataset]
    else:  # FATURA's own totals and dates fail the checks, so the agent is not evaluated on it
        datasets = [d for d in DATASET_FIELDS if not (args.agent and d == "fatura")]

    tables, details, summary = [], [], {}
    for name in datasets:  # run everything first, then print all tables together
        results = run(name, args.limit, args.agent)
        pairs = [(p, g) for _, p, g, _ in results]
        counts = {"fields": score(pairs, DATASET_FIELDS[name])}
        if name == "own":  # only the own set has labelled line items
            counts["line_items"] = score_line_items(pairs)
        head = f"## {name}: {len(pairs)} files, {sum(p is None for p, _ in pairs)} extraction errors\n"
        t = head + "\n" + table(counts["fields"])
        if "line_items" in counts:
            t += "\n\n### Line items\n\n" + table(counts["line_items"])
        summary[name] = {k: {f: dict(zip(("precision", "recall", "f1"), c.prf())) | vars(c)
                             for f, c in v.items()} for k, v in counts.items()}
        if args.agent:
            md, summary[name]["agent"] = _agent_section(results, DATASET_FIELDS[name])
            t += "\n\n" + md
        tables.append(t)
        details.append(f"## {name}\n\n" + _errors_section(results, DATASET_FIELDS[name]))
    print("\n\n".join(tables))

    if args.report:
        REPORTS.mkdir(exist_ok=True)
        mode = f"agent (max {settings.max_retries} retries)" if args.agent else "single extraction call"
        meta = f"Model: `{settings.llm_provider}/{settings.gemini_model}`, {mode}. Date: {date.today()}."
        md = f"# Evaluation report: {args.report}\n\n{meta}\n\n# Scores\n\n" + "\n\n".join(tables)
        md += "\n\n# Errors\n\n" + "\n\n".join(details)
        (REPORTS / f"{args.report}.md").write_text(md, encoding="utf-8")
        (REPORTS / f"{args.report}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(f"\nreport written to {REPORTS / args.report}.md")


if __name__ == "__main__":
    main()
