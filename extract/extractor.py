"""Extract an Invoice from page images with one structured-output LLM call."""

import types
import typing
from datetime import date
from decimal import Decimal
from pathlib import Path

from pydantic import BaseModel, ValidationError

from extract.normalize import normalize
from llm import LLMProvider, get_provider
from schema import Invoice

SCHEMA_DOC = (Path(__file__).parent.parent / "schema" / "schema.md").read_text(encoding="utf-8")

PROMPT = f"""You read invoices and receipts. The images are the pages of ONE document, in order.
Fill in the JSON fields from what is printed on the document.

Rules:
- Copy text exactly as printed. Do not translate, correct or reformat names, addresses or invoice numbers.
- Use null for any field that is not printed. Never guess, and never calculate a value from other values.
- Amounts and quantities are the exception: always rewrite them as a plain decimal with a dot,
  no currency symbol and no thousands separator, whatever the printed style.
  For example "1.234,50 €" -> "1234.50", "USD 1,234.50" -> "1234.50", "7,5" -> "7.5".
- Dates are also rewritten, as YYYY-MM-DD.
- currency: ISO 4217 code only when the document shows it unambiguously, otherwise null.
- line_items: every row of the item table, in printed order; [] if there is no item table.

Field definitions (follow these exactly):

{SCHEMA_DOC}"""


class ExtractionError(Exception):
    """The model's answer could not be turned into an Invoice. `raw` holds the answer."""

    def __init__(self, message: str, raw: dict):
        super().__init__(message)
        self.raw = raw


def _json_type(annotation) -> dict:
    """JSON schema for one field type. Amounts and dates are strings; Pydantic parses them."""
    args = typing.get_args(annotation)
    if typing.get_origin(annotation) in (typing.Union, types.UnionType):  # X | None
        (inner,) = [a for a in args if a is not type(None)]
        schema = _json_type(inner)
        return {**schema, "type": [schema["type"], "null"]}
    if typing.get_origin(annotation) is list:
        return {"type": "array", "items": _json_type(args[0])}
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return llm_schema(annotation)
    if annotation in (str, Decimal, date):
        return {"type": "string"}
    raise TypeError(f"no JSON type for {annotation}")


def llm_schema(model: type[BaseModel] = Invoice) -> dict:
    """JSON schema for the model's answer: every key required, empty values are null."""
    props = {name: _json_type(f.annotation) for name, f in model.model_fields.items()}
    return {"type": "object", "properties": props, "required": list(props)}


def extract(pages: list[bytes], provider: LLMProvider | None = None, feedback: str | None = None) -> Invoice:
    """Send the page images to the LLM and parse the answer into an Invoice.

    feedback: problems found in a previous attempt, added to the prompt for a retry.
    """
    if not pages:
        raise ValueError("no pages to extract from")
    prompt = f"{PROMPT}\n\n{feedback}" if feedback else PROMPT
    raw = (provider or get_provider()).generate_json(prompt, pages, llm_schema())
    try:
        return Invoice.model_validate(normalize(raw))
    except ValidationError as e:
        raise ExtractionError(f"answer does not fit the schema: {e}", raw) from e
