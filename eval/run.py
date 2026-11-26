"""Run extraction over an evaluation subset and print the field scores.

Each prediction is saved to data/eval/<dataset>/predictions/<stem>.json (the invoice,
or {"error": ...}). LLM answers are cached, so a rerun only sends files not yet done.

Usage: uv run python -m eval.run <fatura|sroie|own|all> [--limit N]
"""

import argparse
import json
import sys

from config import settings
from eval.score import DATASET_FIELDS, score, score_line_items, table
from eval.subsets import all_subsets
from extract import ExtractionError, extract
from ingest import load_pages
from llm import RetryableError
from schema import Invoice


def run(dataset: str, limit: int | None = None) -> list[tuple[Invoice | None, Invoice]]:
    """Extract every file in the subset; returns (prediction or None, ground truth) pairs."""
    pairs = all_subsets()[dataset][:limit]
    out_dir = settings.data_dir / "eval" / dataset / "predictions"
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for i, (file, gt_file) in enumerate(pairs, 1):
        gt = Invoice.model_validate_json(gt_file.read_text(encoding="utf-8"))
        try:
            pred, saved = extract(load_pages(file)), None
            saved = pred.model_dump(mode="json")
        except ExtractionError as e:
            pred, saved = None, {"error": str(e), "raw": e.raw}
        except RetryableError as e:
            sys.exit(f"stopped at file {i}/{len(pairs)} ({file.name}): {e}\n"
                     "Rate limit or network problem. Rerun later; finished files come from the cache.")
        (out_dir / f"{file.stem}.json").write_text(json.dumps(saved, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[{i}/{len(pairs)}] {file.name}{'  EXTRACTION ERROR' if pred is None else ''}", flush=True)
        results.append((pred, gt))
    return results


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m eval.run", description=__doc__.splitlines()[0])
    parser.add_argument("dataset", choices=[*DATASET_FIELDS, "all"])
    parser.add_argument("--limit", type=int, help="only the first N files per dataset (cheap check)")
    args = parser.parse_args()
    datasets = list(DATASET_FIELDS) if args.dataset == "all" else [args.dataset]
    reports = []
    for name in datasets:  # run everything first, then print all tables together
        pairs = run(name, args.limit)
        report = f"\n## {name}: {len(pairs)} files, {sum(p is None for p, _ in pairs)} extraction errors\n\n"
        report += table(score(pairs, DATASET_FIELDS[name]))
        if name == "own":  # only the own set has labelled line items
            report += "\n\n### Line items\n\n" + table(score_line_items(pairs))
        reports.append(report)
    print("\n".join(reports))


if __name__ == "__main__":
    main()
