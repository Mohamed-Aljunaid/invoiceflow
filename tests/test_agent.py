"""Tests for the agent graph, with a scripted fake provider (no network)."""

from decimal import Decimal

from agent import Status, run_agent


def _answer(total="11.90", **over):
    base = {
        "supplier": {"name": "ACME", "address": None}, "buyer": {"name": None, "address": None},
        "invoice_number": "1", "invoice_date": "2024-03-01", "due_date": None, "currency": None,
        "line_items": [], "subtotal": "10.00", "discount": None, "tax": "1.90", "total": total,
    }
    return {**base, **over}


class Scripted:
    """Returns the given answers in order and records every prompt."""

    def __init__(self, *answers):
        self.answers, self.prompts = list(answers), []

    def generate_json(self, prompt, images, schema):
        self.prompts.append(prompt)
        return self.answers.pop(0)


def test_valid_first_answer_needs_no_retry():
    p = Scripted(_answer())
    out = run_agent([b"page"], provider=p, max_retries=2)
    assert out["attempts"] == 1 and out["issues"] == []
    assert out["invoice"].total == Decimal("11.90")
    assert out["status"] == Status.APPROVED


def test_retry_fixes_a_misread_total_and_sends_feedback():
    p = Scripted(_answer(total="19.10"), _answer(total="11.90"))
    out = run_agent([b"page"], provider=p, max_retries=2)
    assert out["attempts"] == 2 and out["issues"] == []
    assert out["invoice"].total == Decimal("11.90")
    assert out["status"] == Status.APPROVED  # fixed by the retry
    retry_prompt = p.prompts[1]
    assert "= 11.90, but total is 19.10" in retry_prompt
    assert '"total": "19.10"' in retry_prompt  # previous answer included
    assert "never change a number just" in retry_prompt


def test_stops_after_max_retries_and_keeps_best_attempt():
    bad_twice = _answer(total="19.10", invoice_date=None)  # two issues
    bad_once = _answer(total="19.10")  # one issue
    p = Scripted(bad_twice, bad_once, bad_twice)
    out = run_agent([b"page"], provider=p, max_retries=2)
    assert out["attempts"] == 3
    assert [i.check for i in out["issues"]] == ["totals"]  # attempt 2 was the best
    assert p.answers == []
    assert out["status"] == Status.NEEDS_REVIEW


def test_worse_retry_does_not_replace_earlier_answer():
    p = Scripted(_answer(total="19.10"), _answer(total="19.10", invoice_date=None, supplier={"name": None, "address": None}))
    out = run_agent([b"page"], provider=p, max_retries=1)
    assert out["invoice"].invoice_date is not None


def test_schema_failure_is_retried():
    p = Scripted(_answer(total="see attached"), _answer())
    out = run_agent([b"page"], provider=p, max_retries=2)
    assert out["attempts"] == 2 and out["issues"] == []
    assert "did not fit the schema" in p.prompts[1]


def test_all_attempts_fail_to_parse():
    p = Scripted(_answer(total="x"), _answer(total="y"))
    out = run_agent([b"page"], provider=p, max_retries=1)
    assert out["invoice"] is None and out["issues"][0].check == "schema"
    assert out["status"] == Status.NEEDS_REVIEW


def test_no_retries():
    p = Scripted(_answer(total="19.10"))
    out = run_agent([b"page"], provider=p, max_retries=0)
    assert out["attempts"] == 1 and out["issues"]
