"""Provider-independent LLM call: images + prompt in, JSON matching a schema out.

Every provider gets the same caching, throttling and retries from LLMProvider;
a provider only implements _call().
"""

import hashlib
import json
import time
from abc import ABC, abstractmethod
from pathlib import Path

MAX_ATTEMPTS = 5
BACKOFF_SECONDS = 2.0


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
        self.sleep = time.sleep  # replaced in tests

    def generate_json(self, prompt: str, images: list[bytes], schema: dict) -> dict:
        """Ask the model for JSON that follows `schema`; identical requests come from the cache."""
        for img in images:
            image_mime(img)
        cache_file = self._cache_file(prompt, images, schema)
        if cache_file and cache_file.exists():
            return json.loads(cache_file.read_text(encoding="utf-8"))

        for attempt in range(MAX_ATTEMPTS):
            self._throttle()
            try:
                text = self._call(prompt, images, schema)
                break
            except RetryableError as e:
                if attempt == MAX_ATTEMPTS - 1 or isinstance(e, QuotaExhaustedError):
                    raise
                self.sleep(BACKOFF_SECONDS * 2**attempt)

        result = json.loads(text)  # a non-JSON answer is an error, not cached
        if cache_file:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        return result

    def _throttle(self) -> None:
        """Wait so that calls stay under the requests-per-minute limit."""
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
    def _call(self, prompt: str, images: list[bytes], schema: dict) -> str:
        """Send one request and return the raw JSON text. Raise RetryableError for temporary failures."""
