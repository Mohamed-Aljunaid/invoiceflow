"""Provider-independent LLM call: images + prompt in, JSON matching a schema out.

Every provider gets the same caching, throttling, retries and call statistics from
LLMProvider; a provider only implements _call().

Statistics: while a `recording()` block is active, every generate_json call appends
{cached, latency_s, input_tokens, output_tokens, http_attempts} to its list.
Tracing: when LangSmith tracing is on, each call is traced (images replaced by a count).
"""

import hashlib
import json
import threading
import time
from abc import ABC, abstractmethod
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from langsmith import traceable

MAX_ATTEMPTS = 5
BACKOFF_SECONDS = 2.0

_calls: ContextVar[list[dict] | None] = ContextVar("llm_calls", default=None)


@contextmanager
def recording():
    """Collect statistics of every LLM call made inside the block (per thread/request)."""
    calls: list[dict] = []
    token = _calls.set(calls)
    try:
        yield calls
    finally:
        _calls.reset(token)


def _record(**stats) -> None:
    calls = _calls.get()
    if calls is not None:
        calls.append(stats)


def _trace_inputs(inputs: dict) -> dict:
    """What LangSmith sees: the prompt, never the image bytes."""
    return {"prompt": inputs.get("prompt"), "images": f"{len(inputs.get('images') or [])} image(s)"}


class RetryableError(Exception):
    """A temporary failure (rate limit, server error, network): worth trying again."""


class QuotaExhaustedError(RetryableError):
    """The daily quota is used up: retrying now is pointless, but a later run will work."""


def image_mime(data: bytes) -> str:
    """MIME type of a JPEG or PNG image; anything else is refused."""
    if data.startswith(b"\xff\xd8"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG"):
        return "image/png"
    raise ValueError("only JPEG and PNG images are supported")


class LLMProvider(ABC):
    """Base class: cache, throttle and retry around a provider's _call()."""

    name = "base"

    def __init__(self, model: str, cache_dir: Path | None, max_requests_per_minute: int):
        self.model = model
        self.cache_dir = cache_dir
        self.min_interval = 60.0 / max_requests_per_minute
        self._last_call = 0.0
        self._lock = threading.Lock()  # one shared instance serves all API threads
        self.sleep = time.sleep  # replaced in tests

    @traceable(run_type="llm", name="llm.generate_json", process_inputs=_trace_inputs)
    def generate_json(self, prompt: str, images: list[bytes], schema: dict) -> dict:
        """Ask the model for JSON that follows `schema`; identical requests come from the cache."""
        for img in images:
            image_mime(img)
        start = time.monotonic()
        cache_file = self._cache_file(prompt, images, schema)
        if cache_file and cache_file.exists():
            _record(cached=True, latency_s=time.monotonic() - start, input_tokens=0, output_tokens=0, http_attempts=0)
            return json.loads(cache_file.read_text(encoding="utf-8"))

        for attempt in range(MAX_ATTEMPTS):
            self._throttle()
            try:
                text, usage = self._call(prompt, images, schema)
                break
            except RetryableError as e:
                if attempt == MAX_ATTEMPTS - 1 or isinstance(e, QuotaExhaustedError):
                    raise
                self.sleep(BACKOFF_SECONDS * 2**attempt)

        _record(cached=False, latency_s=time.monotonic() - start, http_attempts=attempt + 1,
                input_tokens=usage.get("input_tokens", 0), output_tokens=usage.get("output_tokens", 0))
        result = json.loads(text)  # a non-JSON answer is an error, not cached
        if cache_file:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        return result

    def _throttle(self) -> None:
        """Wait so that calls stay under the requests-per-minute limit."""
        with self._lock:
            wait = self._last_call + self.min_interval - time.monotonic()
            if wait > 0:
                self.sleep(wait)
            self._last_call = time.monotonic()

    def _cache_file(self, prompt: str, images: list[bytes], schema: dict) -> Path | None:
        if not self.cache_dir:
            return None
        h = hashlib.sha256()
        h.update(json.dumps([self.name, self.model, prompt, schema], sort_keys=True).encode())
        for img in images:
            h.update(hashlib.sha256(img).digest())
        return self.cache_dir / f"{h.hexdigest()}.json"

    @abstractmethod
    def _call(self, prompt: str, images: list[bytes], schema: dict) -> tuple[str, dict]:
        """Send one request; return (raw JSON text, {"input_tokens": n, "output_tokens": n}).

        Raise RetryableError for temporary failures.
        """
