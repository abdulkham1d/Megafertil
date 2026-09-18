"""Backend protocol and the constrained-JSON helper.

Every LLM job in the agent (intent, intake extraction, rephrase) goes through
`structured()`: the backend is asked for JSON matching a Pydantic schema, the output is
validated, one retry carries the validation error back to the model, and a second
failure raises LLMOutputError — the dialogue controller then escalates (owner rule:
"retry once on invalid output then escalate").
"""

from __future__ import annotations

import json
import re
from typing import Protocol, TypeVar

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)

_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


class LLMError(RuntimeError):
    """Transport-level failure (backend unreachable, HTTP error)."""


class LLMOutputError(LLMError):
    """The model did not produce valid JSON for the schema after the retry."""


class ChatBackend(Protocol):
    name: str

    def generate(
        self,
        *,
        system: str,
        user: str,
        json_schema: dict | None = None,
        temperature: float = 0.0,
        max_tokens: int = 512,
    ) -> str: ...


def extract_json(text: str) -> str:
    """Tolerate code fences and chatter around the JSON object."""
    fenced = _FENCE_RE.search(text)
    if fenced:
        text = fenced.group(1)
    start = text.find("{")
    if start == -1:
        return text.strip()
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
    return text[start:].strip()


def structured(
    backend: ChatBackend,
    *,
    system: str,
    user: str,
    schema: type[T],
    retries: int = 1,
    temperature: float = 0.0,
    max_tokens: int = 512,
) -> T:
    prompt = user
    last_error = ""
    for attempt in range(retries + 1):
        raw = backend.generate(
            system=system,
            user=prompt,
            json_schema=schema.model_json_schema(),
            temperature=temperature,
            max_tokens=max_tokens,
        )
        try:
            return schema.model_validate_json(extract_json(raw))
        except (ValidationError, json.JSONDecodeError, ValueError) as exc:
            last_error = str(exc)[:500]
            if attempt < retries:
                prompt = (
                    f"{user}\n\nYour previous output was not valid for the schema:\n{last_error}\n"
                    "Return only a JSON object that matches the schema."
                )
    raise LLMOutputError(f"{backend.name}: invalid {schema.__name__} after retry: {last_error}")
