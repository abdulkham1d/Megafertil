"""Agent configuration: thresholds from CLAUDE.md section 8, budgets from rule 10,
service endpoints from the environment."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
AGENT_DIR = REPO_ROOT / "agent"
ENTRIES_JSON = REPO_ROOT / "kb" / "entries.json"
ROUTING_YAML = AGENT_DIR / "rules" / "routing.yaml"
PHRASES_YAML = AGENT_DIR / "dialogue" / "phrases.yaml"


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


@dataclass(frozen=True)
class RetrievalThresholds:
    """Section 8: >= answer -> answer; [clarify, answer) -> one clarifying question,
    at most `max_clarifications` per topic; below clarify -> escalate."""

    answer: float = 0.80
    clarify: float = 0.65
    max_clarifications: int = 2
    top_k: int = 3


@dataclass(frozen=True)
class DialoguePolicy:
    min_intake_questions: int = 4
    max_intake_questions: int = 10
    off_topic_limit: int = 3
    llm_retries: int = 1


@dataclass(frozen=True)
class Endpoints:
    crm_url: str = field(default_factory=lambda: env("CRM_URL", "http://localhost:8010"))
    crm_token: str = field(default_factory=lambda: env("CRM_TOKEN", ""))
    ollama_url: str = field(default_factory=lambda: env("OLLAMA_URL", "http://localhost:11434"))
    # Smallest Qwen3-family instruct model in the Ollama library (docs/DECISIONS.md).
    ollama_model: str = field(default_factory=lambda: env("OLLAMA_MODEL", "qwen3.5:0.8b"))
    vllm_url: str = field(default_factory=lambda: env("VLLM_URL", "http://localhost:8001/v1"))
    vllm_model: str = field(default_factory=lambda: env("VLLM_MODEL", "Qwen/Qwen3.5-9B"))
    vllm_api_key: str = field(default_factory=lambda: env("VLLM_API_KEY", ""))
    llm_timeout_s: float = field(default_factory=lambda: float(env("LLM_TIMEOUT_S", "120")))


@dataclass(frozen=True)
class AgentConfig:
    lang: str = "ru"
    retrieval: RetrievalThresholds = field(default_factory=RetrievalThresholds)
    policy: DialoguePolicy = field(default_factory=DialoguePolicy)
    endpoints: Endpoints = field(default_factory=Endpoints)
    # KB answers are spoken verbatim (wrapped in fixed phrases) in every backend. LLM
    # rephrase is opt-in (AGENT_REPHRASE=1 or `--rephrase`) and NOT validated for
    # production: the post-check is lexical and let a meaning shift through on the 0.8B
    # model; it needs an offline semantic judge on the 9B before it can be enabled.
    rephrase: bool = field(default_factory=lambda: env("AGENT_REPHRASE", "0") == "1")
    # Text sessions still create a Call; these are the placeholder numbers they carry.
    caller_number: str = "+998000000000"
    agent_number: str = "+998712000000"
