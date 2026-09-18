"""Ollama backend (local development). Uses /api/chat with a JSON-schema `format`
(structured outputs) and thinking disabled, so small Qwen3 models answer directly."""

from __future__ import annotations

import httpx

from agent.config import Endpoints
from agent.llm.base import LLMError


class OllamaBackend:
    name = "ollama"

    def __init__(
        self,
        url: str | None = None,
        model: str | None = None,
        timeout_s: float | None = None,
        client: httpx.Client | None = None,
    ):
        ep = Endpoints()
        self.url = (url or ep.ollama_url).rstrip("/")
        self.model = model or ep.ollama_model
        self._client = client or httpx.Client(timeout=timeout_s or ep.llm_timeout_s)

    def generate(
        self,
        *,
        system: str,
        user: str,
        json_schema: dict | None = None,
        temperature: float = 0.0,
        max_tokens: int = 512,
    ) -> str:
        body: dict = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "stream": False,
            "think": False,
            "options": {"temperature": temperature, "num_predict": max_tokens},
        }
        if json_schema is not None:
            body["format"] = json_schema
        try:
            response = self._client.post(f"{self.url}/api/chat", json=body)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise LLMError(f"ollama request failed: {exc}") from exc
        try:
            return response.json()["message"]["content"]
        except (KeyError, ValueError) as exc:
            raise LLMError(f"ollama returned an unexpected payload: {exc}") from exc
