"""Tests for the local monitoring log and the LangSmith switch."""

import os

from pydantic import SecretStr

from agent import run_agent
from agent.metrics import read_log, summarize
from config import Settings, enable_langsmith
from tests.test_agent import Scripted, _answer


def test_every_agent_run_is_logged():
    run_agent([b"page"], provider=Scripted(_answer()), max_retries=2)
    run_agent([b"page"], provider=Scripted(_answer(total="19.10"), _answer(total="19.10")), max_retries=1)
    first, second = read_log()
    assert (first["status"], first["attempts"], first["retries"], first["failed_checks"]) == ("approved", 1, 0, [])
    assert (second["status"], second["attempts"], second["failed_checks"]) == ("needs_review", 2, ["totals"])
    assert second["latency_s"] >= 0 and "time" in second


def test_page_images_are_not_in_the_traced_graph_state():
    from agent.graph import State

    assert set(State.__annotations__) == {"attempts"}  # LangGraph traces the state to LangSmith


def _entry(status="approved", attempts=1, latency=2.0, checks=(), calls=1, cached=0, tin=1000, tout=100):
    return {"time": "2026-11-27T10:00:00+00:00", "status": status, "attempts": attempts, "retries": attempts - 1,
            "failed_checks": list(checks), "latency_s": latency, "llm_calls": calls, "cached_calls": cached,
            "http_attempts": calls - cached, "input_tokens": tin, "output_tokens": tout}


def test_summary():
    entries = [_entry(), _entry(latency=4.0, cached=1, tin=0, tout=0),
               _entry("needs_review", attempts=3, latency=12.0, checks=["line_math"], calls=3),
               _entry("needs_review", attempts=3, latency=10.0, checks=["line_math", "totals"], calls=3)]
    s = summarize(entries)
    assert s["documents"] == 4
    assert s["review_rate"] == 0.5 and s["retry_rate"] == 0.5 and s["avg_attempts"] == 2.0
    assert s["latency_s"] == {"avg": 7.0, "p95": 12.0, "max": 12.0}
    assert s["cache_hit_rate"] == round(1 / 8, 3)
    assert s["tokens"] == {"input": 3000, "output": 300}
    assert s["failed_checks"] == {"line_math": 2, "totals": 1}
    assert summarize([]) == {"documents": 0}


def test_langsmith_is_off_unless_enabled_with_a_key(monkeypatch):
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    monkeypatch.setenv("LANGSMITH_TRACING", "true")  # a stray shell variable must not turn tracing on

    def make(**kw):
        return Settings(_env_file=None, **kw)  # ignore the developer's real .env

    assert enable_langsmith(make(langsmith_tracing=False)) is False
    assert os.environ["LANGSMITH_TRACING"] == "false"
    assert enable_langsmith(make(langsmith_tracing=True)) is False  # no key
    on = make(langsmith_tracing=True, langsmith_api_key=SecretStr("k"), langsmith_project="p")
    assert enable_langsmith(on) is True
    assert (os.environ["LANGSMITH_TRACING"], os.environ["LANGSMITH_PROJECT"]) == ("true", "p")
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
