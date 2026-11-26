"""Tests for the evaluation report helpers."""

from decimal import Decimal

from eval.run import _agent_section
from schema import Invoice


def test_agent_section_counts_review_and_errors():
    right, wrong = Invoice(total=Decimal("1")), Invoice(total=Decimal("2"))
    gt = Invoice(total=Decimal("1"))
    results = [
        ("a", right, gt, {"status": "approved", "attempts": 1}),
        ("b", wrong, gt, {"status": "approved", "attempts": 1}),  # approved but wrong
        ("c", wrong, gt, {"status": "needs_review", "attempts": 3}),  # caught
        ("d", right, gt, {"status": "needs_review", "attempts": 3}),  # needless review
    ]
    md, stats = _agent_section(results, ["total"])
    assert stats == {"files": 4, "approved": 2, "needs_review": 2, "requests": 8,
                     "approved_but_wrong": 1, "review_and_wrong": 1, "files_with_errors": 2}
    assert "| 4 | 2 | 2 | 50% | 8 | 1 | 1 of 2 |" in md
