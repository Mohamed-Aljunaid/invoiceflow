"""Placeholders for the optional providers. They show where Claude and OpenAI plug in."""

from llm.base import LLMProvider


class AnthropicProvider(LLMProvider):
    """Claude: not implemented yet."""

    name = "anthropic"

    def _call(self, prompt: str, images: list[bytes], schema: dict) -> tuple[str, dict]:
        raise NotImplementedError("AnthropicProvider is a stub; use LLM_PROVIDER=gemini")


class OpenAIProvider(LLMProvider):
    """OpenAI: not implemented yet."""

    name = "openai"

    def _call(self, prompt: str, images: list[bytes], schema: dict) -> tuple[str, dict]:
        raise NotImplementedError("OpenAIProvider is a stub; use LLM_PROVIDER=gemini")
