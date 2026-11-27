"""Local monitoring: one JSON line per processed document, and a summary of them.

The log (data/logs/extractions.jsonl) is the always-on fallback when LangSmith tracing
is off or unreachable. Each line: time, status, attempts, failed checks, latency,
LLM calls, cache hits and tokens. Evaluation runs with --agent are logged too.

Usage: uv run python -m agent.metrics
"""

import json
import logging
import statistics
import threading
from collections import Counter
from datetime import datetime, timezone

from config import settings

log = logging.getLogger("invoiceflow")
_write_lock = threading.Lock()


def log_path():
    return settings.data_dir / "logs" / "extractions.jsonl"


def log_run(status: str, attempts: int, issues: list, latency_s: float, calls: list[dict]) -> dict:
    """Append one document's numbers to the log and print a one-line summary."""
    entry = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "status": status,
        "attempts": attempts,
        "retries": attempts - 1,
        "failed_checks": sorted({i.check for i in issues}),
        "latency_s": round(latency_s, 2),
        "llm_calls": len(calls),
        "cached_calls": sum(c["cached"] for c in calls),
        "http_attempts": sum(c["http_attempts"] for c in calls),
        "input_tokens": sum(c["input_tokens"] for c in calls),
        "output_tokens": sum(c["output_tokens"] for c in calls),
    }
    path = log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with _write_lock, path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    log.info("invoice %s after %d attempt(s), %.1f s, %d tokens%s", status, attempts, latency_s,
             entry["input_tokens"] + entry["output_tokens"],
             f", failed: {', '.join(entry['failed_checks'])}" if issues else "")
    return entry


def read_log() -> list[dict]:
    path = log_path()
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def summarize(entries: list[dict]) -> dict:
    """Review rate, latency, retries, tokens and failed checks over the given log entries."""
    n = len(entries)
    if n == 0:
        return {"documents": 0}
    latencies = sorted(e["latency_s"] for e in entries)
    calls = sum(e["llm_calls"] for e in entries)
    return {
        "documents": n,
        "review_rate": round(sum(e["status"] == "needs_review" for e in entries) / n, 3),
        "retry_rate": round(sum(e["retries"] > 0 for e in entries) / n, 3),
        "avg_attempts": round(statistics.mean(e["attempts"] for e in entries), 2),
        "latency_s": {
            "avg": round(statistics.mean(latencies), 2),
            "p95": latencies[min(n - 1, round(0.95 * (n - 1)))],
            "max": latencies[-1],
        },
        "llm_calls": calls,
        "cache_hit_rate": round(sum(e["cached_calls"] for e in entries) / calls, 3) if calls else 0.0,
        "tokens": {
            "input": sum(e["input_tokens"] for e in entries),
            "output": sum(e["output_tokens"] for e in entries),
        },
        "failed_checks": dict(Counter(c for e in entries for c in e["failed_checks"]).most_common()),
        "first": entries[0]["time"],
        "last": entries[-1]["time"],
    }


if __name__ == "__main__":
    print(json.dumps(summarize(read_log()), indent=2))
