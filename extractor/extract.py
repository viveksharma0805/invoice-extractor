"""
Send one PDF to one model and get back a parsed Invoice, plus what it cost.

Both providers get the same three things:
  1. the system prompt (rules),
  2. the PDF itself (the model reads the page, so scans work too),
  3. the JSON schema (structured output: the reply must fit the form).

Note on temperature: the current Claude models no longer accept a temperature
setting at all, and OpenAI's reasoning models don't either. Consistency now comes
from structured output, clear rules and low "effort". We measure it with the eval
instead of assuming it.
"""
import base64
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from pydantic import ValidationError

from .models import MODELS, cost_usd
from .prompt import SYSTEM_PROMPT, USER_PROMPT
from .schema import Invoice, json_schema


@dataclass
class ExtractionResult:
    model_key: str
    invoice: Optional[Invoice] = None
    error: Optional[str] = None
    input_tokens: int = 0
    output_tokens: int = 0
    latency_s: float = 0.0
    raw_json: Optional[str] = field(default=None, repr=False)

    @property
    def cost_usd(self):
        return cost_usd(self.model_key, self.input_tokens, self.output_tokens)


def _pdf_b64(path: Path) -> str:
    return base64.standard_b64encode(path.read_bytes()).decode("utf-8")


def _call_claude(model: str, pdf: Path) -> tuple[str, int, int]:
    import anthropic

    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment
    response = client.messages.create(
        model=model,
        max_tokens=8000,
        system=SYSTEM_PROMPT,
        messages=[{
            "role": "user",
            "content": [
                {"type": "document",
                 "source": {"type": "base64", "media_type": "application/pdf", "data": _pdf_b64(pdf)}},
                {"type": "text", "text": USER_PROMPT},
            ],
        }],
        output_config={
            "format": {"type": "json_schema", "schema": json_schema()},
            "effort": "low",  # extraction is a simple task: less thinking = cheaper and faster
        },
    )
    if response.stop_reason in ("refusal", "max_tokens"):
        raise RuntimeError(f"Claude stopped early: {response.stop_reason}")
    text = next(b.text for b in response.content if b.type == "text")
    return text, response.usage.input_tokens, response.usage.output_tokens


def _call_openai(model: str, pdf: Path) -> tuple[str, int, int]:
    from openai import OpenAI

    client = OpenAI()  # reads OPENAI_API_KEY from the environment
    response = client.responses.create(
        model=model,
        instructions=SYSTEM_PROMPT,
        input=[{
            "role": "user",
            "content": [
                {"type": "input_file", "filename": pdf.name,
                 "file_data": f"data:application/pdf;base64,{_pdf_b64(pdf)}"},
                {"type": "input_text", "text": USER_PROMPT},
            ],
        }],
        text={"format": {"type": "json_schema", "name": "invoice", "schema": json_schema(), "strict": True}},
    )
    return response.output_text, response.usage.input_tokens, response.usage.output_tokens


def extract(pdf_path: str | Path, model_key: str) -> ExtractionResult:
    pdf = Path(pdf_path)
    cfg = MODELS[model_key]
    result = ExtractionResult(model_key=model_key)
    call = _call_claude if cfg["provider"] == "anthropic" else _call_openai

    start = time.perf_counter()
    try:
        text, result.input_tokens, result.output_tokens = call(cfg["model"], pdf)
        result.raw_json = text
        # Second check: the shape is guaranteed by the API, but we verify it anyway.
        result.invoice = Invoice.model_validate(json.loads(text))
    except (ValidationError, json.JSONDecodeError) as e:
        result.error = f"Bad JSON from model: {e}"
    except Exception as e:  # network, auth, rate limit: record it, don't crash a 18-invoice run
        result.error = f"{type(e).__name__}: {e}"
    result.latency_s = time.perf_counter() - start
    return result
