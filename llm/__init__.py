"""LLM providers. Use get_provider(); nothing outside llm/ should import a provider SDK."""

from functools import cache

from config import settings
from llm.base import LLMProvider, QuotaExhaustedError, RetryableError


@cache  # one shared instance, so the requests-per-minute throttle sees every call
def get_provider() -> LLMProvider:
    """The provider named by LLM_PROVIDER, with caching under data/cache/llm."""
    common = {
        "cache_dir": settings.data_dir / "cache" / "llm",
        "max_requests_per_minute": settings.llm_max_requests_per_minute,
    }
    if settings.llm_provider == "gemini":
        from llm.gemini import GeminiProvider

        return GeminiProvider(settings.gemini_api_key.get_secret_value(), settings.gemini_model, **common)
    if settings.llm_provider in ("anthropic", "openai"):
        from llm.stubs import AnthropicProvider, OpenAIProvider

        cls = AnthropicProvider if settings.llm_provider == "anthropic" else OpenAIProvider
        return cls(model="", **common)
    raise ValueError(f"unknown LLM_PROVIDER {settings.llm_provider!r}")


__all__ = ["LLMProvider", "QuotaExhaustedError", "RetryableError", "get_provider"]
