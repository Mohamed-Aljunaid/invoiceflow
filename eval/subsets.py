"""Pick the evaluation subsets and check that every file has valid ground truth.

The choice is deterministic (fixed seed), so the same files are used on every run:
- FATURA: from the official test split (strat1_test.csv), spread evenly over templates.
- SROIE: a fixed random sample; missing images are downloaded from Hugging Face.
- Own set: the first N generated invoices.

Usage: uv run python -m eval.subsets
"""

import random
import re
import sys
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

from config import settings
from schema import Invoice

SEED = 7
SROIE_IMAGE_URL = "https://huggingface.co/datasets/Voxel51/scanned_receipts/resolve/main/data/{}.jpg"


def fatura(data: Path, count: int) -> list[tuple[Path, Path]]:
    """Up to `count` test-split invoices, taken round-robin over the templates."""
    split = (data / "raw/fatura/strat1_test.csv").read_text(encoding="utf-8").splitlines()[1:]
    by_template = defaultdict(list)
    for row in split:
        stem = Path(row.split(",")[0]).stem
        by_template[int(re.match(r"Template(\d+)_", stem)[1])].append(stem)
    rng = random.Random(SEED)
    queues = [rng.sample(v, len(v)) for _, v in sorted(by_template.items())]
    stems = []
    while len(stems) < count and any(queues):
        stems += [q.pop() for q in queues if q][: count - len(stems)]
    return [(data / f"raw/fatura/images/{s}.jpg", data / f"fatura/ground_truth/{s}.json") for s in stems]


def sroie(data: Path, count: int) -> list[tuple[Path, Path]]:
    """A fixed random sample of `count` receipts."""
    stems = sorted(p.stem for p in (data / "sroie/ground_truth").glob("*.json"))
    picked = sorted(random.Random(SEED).sample(stems, min(count, len(stems))))
    return [(data / f"raw/sroie/images/{s}.jpg", data / f"sroie/ground_truth/{s}.json") for s in picked]


def own(data: Path, count: int) -> list[tuple[Path, Path]]:
    """The first `count` generated invoices (PDF or JPG)."""
    gts = sorted((data / "own/ground_truth").glob("*.json"))[:count]
    return [(next((data / "own/files").glob(f"{g.stem}.*"), data / "own/files" / g.stem), g) for g in gts]


def download(url: str, dest: Path, tries: int = 4) -> None:
    """Download one JPEG with retry and backoff; refuse anything that is not a JPEG."""
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                body = r.read()
            if not body.startswith(b"\xff\xd8"):
                raise ValueError(f"not a JPEG: {url}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(body)
            return
        except OSError:
            if attempt == tries - 1:
                raise
            time.sleep(2**attempt)


def check(pairs: list[tuple[Path, Path]]) -> list[str]:
    """Problems found: missing files or ground truth that fails the schema."""
    problems = []
    for file, gt in pairs:
        if not file.exists():
            problems.append(f"missing file {file}")
        try:
            Invoice.model_validate_json(gt.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            problems.append(f"bad ground truth {gt}: {e}")
    return problems


def all_subsets(data: Path = settings.data_dir) -> dict[str, list[tuple[Path, Path]]]:
    """The three evaluation subsets with their configured sizes."""
    return {
        "fatura": fatura(data, settings.eval_fatura_count),
        "sroie": sroie(data, settings.eval_sroie_count),
        "own": own(data, settings.eval_own_count),
    }


def main() -> None:
    """Download missing SROIE images, then check every subset."""
    subsets = all_subsets()
    for file, _ in subsets["sroie"]:
        if not file.exists():
            download(SROIE_IMAGE_URL.format(file.stem), file)
    failed = False
    for name, pairs in subsets.items():
        problems = check(pairs)
        print(f"{name}: {len(pairs)} files, {len(problems)} problems")
        for p in problems[:10]:
            print("  ", p)
        failed |= bool(problems)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
