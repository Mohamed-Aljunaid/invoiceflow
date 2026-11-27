"""Tests for the LLM layer, without network calls."""

import json
from types import SimpleNamespace

import pytest
from google.genai import errors

from llm.base import MAX_ATTEMPTS, LLMProvider, QuotaExhaustedError, RetryableError
from llm.gemini import GeminiProvider

JPEG = b"\xff\xd8\xff\xe0fake"
SCHEMA = {"type": "object", "properties": {"total": {"type": "string"}}}


class FakeProvider(LLMProvider):
    name = "fake"

    def __init__(self, answers, **kw):
        super().__init__("m", kw.get("cache_dir"), kw.get("rpm", 600))
        self.answers = list(answers)
        self.calls = 0
        self.sleeps = []
        self.sleep = self.sleeps.append

    def _call(self, prompt, images, schema):
        self.calls += 1
        a = self.answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a, {"input_tokens": 100, "output_tokens": 20}


def test_same_request_is_answered_from_cache(tmp_path):
    p = FakeProvider(['{"total": "1.00"}'], cache_dir=tmp_path)
    assert p.generate_json("read", [JPEG], SCHEMA) == {"total": "1.00"}
    assert p.generate_json("read", [JPEG], SCHEMA) == {"total": "1.00"}
    assert p.calls == 1


def test_different_image_is_not_a_cache_hit(tmp_path):
    p = FakeProvider(['{"a": 1}', '{"a": 2}'], cache_dir=tmp_path)
    p.generate_json("read", [JPEG], SCHEMA)
    assert p.generate_json("read", [JPEG + b"x"], SCHEMA) == {"a": 2}


def test_retries_with_growing_backoff_then_succeeds():
    p = FakeProvider([RetryableError("429"), RetryableError("503"), '{"ok": true}'])
    assert p.generate_json("read", [], SCHEMA) == {"ok": True}
    backoffs = [s for s in p.sleeps if s >= 1]
    assert backoffs == sorted(backoffs) and len(backoffs) == 2


def test_gives_up_after_max_attempts():
    p = FakeProvider([RetryableError("429")] * MAX_ATTEMPTS)
    with pytest.raises(RetryableError):
        p.generate_json("read", [], SCHEMA)
    assert p.calls == MAX_ATTEMPTS


def test_calls_are_recorded_with_tokens_and_cache_hits(tmp_path):
    from llm.base import recording

    p = FakeProvider([RetryableError("503"), '{"a": 1}'], cache_dir=tmp_path)
    with recording() as calls:
        p.generate_json("read", [JPEG], SCHEMA)
        p.generate_json("read", [JPEG], SCHEMA)  # cache hit
    assert [(c["cached"], c["http_attempts"], c["input_tokens"], c["output_tokens"]) for c in calls] == [
        (False, 2, 100, 20), (True, 0, 0, 0)]
    p2 = FakeProvider(['{"a": 2}'])
    p2.generate_json("outside", [], SCHEMA)  # no recording block: nothing collected, no error


def test_trace_inputs_never_contain_image_bytes():
    from llm.base import _trace_inputs

    traced = _trace_inputs({"self": object(), "prompt": "read", "images": [JPEG, JPEG], "schema": SCHEMA})
    assert traced == {"prompt": "read", "images": "2 image(s)"}


def test_daily_quota_stops_at_once():
    p = FakeProvider([QuotaExhaustedError("PerDay"), '{"never": 1}'])
    with pytest.raises(QuotaExhaustedError):
        p.generate_json("read", [], SCHEMA)
    assert p.calls == 1


def test_gemini_daily_quota_is_recognised():
    msg = {"error": {"message": "Quota exceeded: GenerateRequestsPerDayPerProjectPerModel-FreeTier", "status": "X"}}
    g, _ = _gemini(errors.APIError(429, msg))
    with pytest.raises(QuotaExhaustedError):
        g._call("p", [], SCHEMA)


def test_other_errors_are_not_retried():
    p = FakeProvider([ValueError("bad request"), '{"never": 1}'])
    with pytest.raises(ValueError):
        p.generate_json("read", [], SCHEMA)
    assert p.calls == 1


def test_throttle_spaces_calls(tmp_path):
    p = FakeProvider(['{"a": 1}', '{"a": 2}'], rpm=10)  # one call per 6 s
    p.generate_json("one", [], SCHEMA)
    p.generate_json("two", [], SCHEMA)
    assert any(5 < s <= 6 for s in p.sleeps)


def test_non_image_bytes_are_refused():
    with pytest.raises(ValueError):
        FakeProvider([]).generate_json("read", [b"%PDF-1.7"], SCHEMA)


def _gemini(outcome):
    def generate_content(**kw):
        if isinstance(outcome, Exception):
            raise outcome
        generate_content.kw = kw
        usage = SimpleNamespace(prompt_token_count=1200, candidates_token_count=150, thoughts_token_count=None)
        return SimpleNamespace(text=outcome, usage_metadata=usage)

    g = GeminiProvider("key", "model-x", cache_dir=None, max_requests_per_minute=600)
    g.client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    return g, generate_content


def test_gemini_sends_images_prompt_and_schema():
    g, fake = _gemini(json.dumps({"total": "9.00"}))
    assert g._call("read this", [JPEG], SCHEMA) == ('{"total": "9.00"}', {"input_tokens": 1200, "output_tokens": 150})
    assert fake.kw["model"] == "model-x"
    assert fake.kw["contents"][-1] == "read this"
    assert fake.kw["config"].response_json_schema == SCHEMA
    assert fake.kw["config"].response_mime_type == "application/json"


@pytest.mark.parametrize("code, retryable", [(429, True), (503, True), (400, False), (403, False)])
def test_gemini_error_mapping(code, retryable):
    g, _ = _gemini(errors.APIError(code, {"error": {"message": "x", "status": "X"}}))
    with pytest.raises(RetryableError if retryable else errors.APIError):
        g._call("p", [], SCHEMA)


def test_get_provider_returns_one_shared_instance(monkeypatch):
    from config import settings
    from llm import get_provider

    monkeypatch.setattr(settings, "llm_provider", "openai")  # a stub: no key needed
    get_provider.cache_clear()
    try:
        assert get_provider() is get_provider()
    finally:
        get_provider.cache_clear()


def test_gemini_needs_key_and_model():
    with pytest.raises(ValueError):
        GeminiProvider("", "model-x", cache_dir=None, max_requests_per_minute=10)
