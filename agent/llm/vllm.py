"""vLLM backend (production): OpenAI-compatible /v1/chat/completions with a JSON-schema
response_format (guided decoding). Any OpenAI-compatible server works the same way."""

from __future__ import annotations

import httpx

from agent.config import Endpoints
from agent.llm.base import LLMError


class VLLMBackend:
    name = "vllm"

    def __init__(
        self,
        url: str | None = None,
        model: str | None = None,
        api_key: str | None = None,
        timeout_s: float | None = None,
        client: httpx.Client | None = None,
    ):
        ep = Endpoints()
        self.url = (url or ep.vllm_url).rstrip("/")
        self.model = model or ep.vllm_model
        self.api_key = api_key if api_key is not None else ep.vllm_api_key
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
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_schema is not None:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": json_schema.get("title", "output"), "schema": json_schema},
            }
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        try:
            response = self._client.post(f"{self.url}/chat/completions", json=body, headers=headers)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise LLMError(f"vllm request failed: {exc}") from exc
        try:
            return response.json()["choices"][0]["message"]["content"]
        except (KeyError, IndexError, ValueError) as exc:
            raise LLMError(f"vllm returned an unexpected payload: {exc}") from exc
