"""The extraction agent as a LangGraph graph.

    extract -> validate -> (issues and retries left?) -> extract again, else finish

A retry sends the previous answer and the problems found, and asks the model to read
the document again. The result is the attempt with the fewest issues, so a worse retry
never replaces a better earlier answer.
"""

import json
import time
from enum import Enum
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from config import settings
from extract import ExtractionError, extract
from agent.metrics import log_run
from llm import LLMProvider
from llm.base import recording
from schema import Invoice
from validate import Issue, validate

FEEDBACK = """A previous reading of this document had these problems:
{problems}

Previous answer:
{previous}

Look at the document again and return the corrected JSON. Re-read the values named above
carefully, digit by digit. Keep values you are sure of. If the printed document itself
really does not add up, return the values exactly as printed: never change a number just
to make the checks pass."""


class Status(str, Enum):
    APPROVED = "approved"  # every check passed: no human needed
    NEEDS_REVIEW = "needs_review"  # checks still fail after retries, or nothing could be parsed


def status_for(invoice: Invoice | None, issues: list[Issue]) -> Status:
    """Approved only when there is an invoice and no check failed."""
    return Status.APPROVED if invoice is not None and not issues else Status.NEEDS_REVIEW


class Attempt(TypedDict):
    invoice: Invoice | None
    raw: dict | None
    issues: list[Issue]


class State(TypedDict):
    # The page images are not part of the state: LangGraph traces the state, and images
    # must never be sent to LangSmith. The nodes get them from build_graph instead.
    attempts: list[Attempt]


def _feedback(last: Attempt) -> str:
    problems = "\n".join(f"- {i.message}" for i in last["issues"])
    previous = json.dumps(last["raw"], ensure_ascii=False, default=str)
    return FEEDBACK.format(problems=problems, previous=previous)


def build_graph(pages: list[bytes], provider: LLMProvider | None = None, max_retries: int | None = None):
    """Compile the agent graph for one document's pages.

    provider defaults to LLM_PROVIDER, max_retries to MAX_RETRIES. Invoke with {"attempts": []}.
    """
    retries = settings.max_retries if max_retries is None else max_retries

    def extract_node(state: State) -> dict:
        feedback = _feedback(state["attempts"][-1]) if state["attempts"] else None
        try:
            inv = extract(pages, provider=provider, feedback=feedback)
            attempt = Attempt(invoice=inv, raw=inv.model_dump(mode="json"), issues=[])
        except ExtractionError as e:
            parse = Issue("schema", (), f"The answer did not fit the schema: {e}")
            attempt = Attempt(invoice=None, raw=e.raw, issues=[parse])
        return {"attempts": [*state["attempts"], attempt]}

    def validate_node(state: State) -> dict:
        last = state["attempts"][-1]
        if last["invoice"] is not None:
            last = {**last, "issues": validate(last["invoice"])}
        return {"attempts": [*state["attempts"][:-1], last]}

    def route(state: State) -> str:
        done = not state["attempts"][-1]["issues"] or len(state["attempts"]) > retries
        return END if done else "extract"

    g = StateGraph(State)
    g.add_node("extract", extract_node)
    g.add_node("validate", validate_node)
    g.add_edge(START, "extract")
    g.add_edge("extract", "validate")
    g.add_conditional_edges("validate", route, ["extract", END])
    return g.compile()


def best_attempt(attempts: list[Attempt]) -> Attempt:
    """The parsed attempt with the fewest issues (the latest on ties); a failed parse only if all failed."""
    ranked = sorted(enumerate(attempts), key=lambda ia: (ia[1]["invoice"] is None, len(ia[1]["issues"]), -ia[0]))
    return ranked[0][1]


def run_agent(pages: list[bytes], provider: LLMProvider | None = None, max_retries: int | None = None) -> dict:
    """Run the graph on one document.

    Returns the best invoice, its remaining issues, the number of attempts and the status
    (approved, or needs_review with the issues explaining why).
    """
    start = time.monotonic()
    with recording() as calls:
        state = build_graph(pages, provider, max_retries).invoke({"attempts": []})
    best = best_attempt(state["attempts"])
    out = {
        "invoice": best["invoice"],
        "issues": best["issues"],
        "attempts": len(state["attempts"]),
        "status": status_for(best["invoice"], best["issues"]),
    }
    log_run(out["status"].value, out["attempts"], out["issues"], time.monotonic() - start, calls)
    return out
