"""Run extraction over an evaluation subset and print the field scores.

Each prediction is saved to data/eval/<dataset>/predictions/<stem>.json (the invoice,
or {"error": ...}). LLM answers are cached, so a rerun only sends files not yet done.
With --report NAME, scores and every field error are also written to
eval/reports/NAME.md and NAME.json.

Usage: uv run python -m eval.run <fatura|sroie|own|all> [--limit N] [--report NAME]
"""

import argparse
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from config import settings
from eval.score import DATASET_FIELDS, field_errors, score, score_line_items, table
from eval.subsets import all_subsets
from extract import ExtractionError, extract
from ingest import load_pages
from llm import RetryableError
from schema import Invoice

REPORTS = Path(__file__).parent / "reports"
ERRORS_PER_FIELD = 30  # keep reports readable


def run(dataset: str, limit: int | None = None) -> list[tuple[str, Invoice | None, Invoice]]:
    """Extract every file in the subset; returns (file name, prediction or None, ground truth)."""
    pairs = all_subsets()[dataset][:limit]
    out_dir = settings.data_dir / "eval" / dataset / "predictions"
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for i, (file, gt_file) in enumerate(pairs, 1):
        gt = Invoice.model_validate_json(gt_file.read_text(encoding="utf-8"))
        try:
            pred = extract(load_pages(file))
            saved = pred.model_dump(mode="json")
        except ExtractionError as e:
            pred, saved = None, {"error": str(e), "raw": e.raw}
        except RetryableError as e:
            sys.exit(f"stopped at file {i}/{len(pairs)} ({file.name}): {e}\n"
                     "Rate limit or network problem. Rerun later; finished files come from the cache.")
        (out_dir / f"{file.stem}.json").write_text(json.dumps(saved, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[{i}/{len(pairs)}] {file.name}{'  EXTRACTION ERROR' if pred is None else ''}", flush=True)
        results.append((file.name, pred, gt))
    return results


def _errors_section(results, fields) -> str:
    """Files with the most errors, then every error grouped by field."""
    errors = [(name, *e) for name, pred, gt in results for e in field_errors(pred, gt, fields)]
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
    args = parser.parse_args()
    datasets = list(DATASET_FIELDS) if args.dataset == "all" else [args.dataset]

    tables, details, summary = [], [], {}
    for name in datasets:  # run everything first, then print all tables together
        results = run(name, args.limit)
        pairs = [(p, g) for _, p, g in results]
        counts = {"fields": score(pairs, DATASET_FIELDS[name])}
        if name == "own":  # only the own set has labelled line items
            counts["line_items"] = score_line_items(pairs)
        head = f"## {name}: {len(pairs)} files, {sum(p is None for p, _ in pairs)} extraction errors\n"
        t = head + "\n" + table(counts["fields"])
        if "line_items" in counts:
            t += "\n\n### Line items\n\n" + table(counts["line_items"])
        tables.append(t)
        details.append(f"## {name}\n\n" + _errors_section(results, DATASET_FIELDS[name]))
        summary[name] = {k: {f: dict(zip(("precision", "recall", "f1"), c.prf())) | vars(c)
                             for f, c in v.items()} for k, v in counts.items()}
    print("\n\n".join(tables))

    if args.report:
        REPORTS.mkdir(exist_ok=True)
        meta = f"Model: `{settings.llm_provider}/{settings.gemini_model}`. Date: {date.today()}."
        md = f"# Evaluation report: {args.report}\n\n{meta}\n\n# Scores\n\n" + "\n\n".join(tables)
        md += "\n\n# Errors\n\n" + "\n\n".join(details)
        (REPORTS / f"{args.report}.md").write_text(md, encoding="utf-8")
        (REPORTS / f"{args.report}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(f"\nreport written to {REPORTS / args.report}.md")


if __name__ == "__main__":
    main()
