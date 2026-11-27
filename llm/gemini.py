"""Gemini provider (default). Reads images directly and returns schema-constrained JSON."""

import httpx2
from google import genai
from google.genai import errors, types

from llm.base import LLMProvider, QuotaExhaustedError, RetryableError, image_mime

RETRY_CODES = {429, 500, 502, 503, 504}


class GeminiProvider(LLMProvider):
    """Google Gemini through the google-genai SDK."""

    name = "gemini"

    def __init__(self, api_key: str, model: str, **kwargs):
        if not api_key or not model:
            raise ValueError("set GEMINI_API_KEY and GEMINI_MODEL in .env")
        super().__init__(model, **kwargs)
        self.client = genai.Client(api_key=api_key)

    def _call(self, prompt: str, images: list[bytes], schema: dict) -> tuple[str, dict]:
        parts = [types.Part.from_bytes(data=img, mime_type=image_mime(img)) for img in images]
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_json_schema=schema,
            temperature=0,
        )
        try:
            response = self.client.models.generate_content(
                model=self.model, contents=[*parts, prompt], config=config
            )
        except errors.APIError as e:
            if e.code == 429 and "PerDay" in str(e):  # e.g. GenerateRequestsPerDayPerProjectPerModel-FreeTier
                raise QuotaExhaustedError(str(e)) from e
            if e.code in RETRY_CODES:
                raise RetryableError(str(e)) from e
            raise
        except httpx2.TransportError as e:
            raise RetryableError(str(e)) from e
        if not response.text:
            raise RetryableError("empty response")
        meta = response.usage_metadata
        usage = {
            "input_tokens": (meta and meta.prompt_token_count) or 0,
            # thinking tokens are billed as output
            "output_tokens": ((meta and meta.candidates_token_count) or 0) + ((meta and meta.thoughts_token_count) or 0),
        }
        return response.text, usage
