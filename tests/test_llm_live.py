"""One real call to the configured provider. Opt-in: set RUN_LIVE_TESTS=1 (uses API quota)."""

import copy
import io
import os

import pytest
from PIL import Image, ImageDraw

pytestmark = pytest.mark.skipif(os.getenv("RUN_LIVE_TESTS") != "1", reason="set RUN_LIVE_TESTS=1")


def test_reads_total_from_an_image(tmp_path):
    from llm import get_provider

    img = Image.new("RGB", (400, 120), "white")
    ImageDraw.Draw(img).text((20, 40), "TOTAL: 12.50 EUR", fill="black", font_size=32)
    buf = io.BytesIO()
    img.save(buf, format="PNG")

    provider = copy.copy(get_provider())  # do not change the shared instance
    provider.cache_dir = None  # always a real call
    schema = {"type": "object", "properties": {"total": {"type": "string"}}, "required": ["total"]}
    result = provider.generate_json("Return the total amount printed on this image.", [buf.getvalue()], schema)
    assert "12.50" in result["total"]
