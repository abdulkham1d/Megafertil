"""LLM access: one interface, three backends (vllm, ollama, fake)."""

from agent.llm.base import ChatBackend, LLMError, LLMOutputError, structured

__all__ = ["ChatBackend", "LLMError", "LLMOutputError", "get_backend", "structured"]


def get_backend(name: str, **kwargs) -> ChatBackend:
    if name == "fake":
        from agent.llm.fake import FakeBackend

        return FakeBackend(**kwargs)
    if name == "ollama":
        from agent.llm.ollama import OllamaBackend

        return OllamaBackend(**kwargs)
    if name == "vllm":
        from agent.llm.vllm import VLLMBackend

        return VLLMBackend(**kwargs)
    raise ValueError(f"unknown LLM backend {name!r}; use vllm, ollama or fake")
