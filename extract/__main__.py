"""Extract one invoice file and print the JSON.

Usage: uv run python -m extract <invoice.pdf|.jpg|.png>
"""

import argparse
import json
import sys
from pathlib import Path

from extract.extractor import ExtractionError, extract
from ingest import load_pages


def main(argv: list[str] | None = None) -> int:
    """Run the CLI; returns the exit code."""
    parser = argparse.ArgumentParser(prog="python -m extract", description=__doc__.splitlines()[0])
    parser.add_argument("file", type=Path, help="invoice PDF or image")
    args = parser.parse_args(argv)

    try:
        pages = load_pages(args.file)
    except (OSError, ValueError) as e:
        print(f"cannot read {args.file}: {e}", file=sys.stderr)
        return 2
    try:
        invoice = extract(pages)
    except ExtractionError as e:
        print(f"extraction failed: {e}", file=sys.stderr)
        print(json.dumps(e.raw, indent=2, ensure_ascii=False), file=sys.stderr)
        return 1
    print(invoice.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
