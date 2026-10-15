"""Where the routing table lives. Nothing else: the voice agent's thresholds, budgets
and endpoints went with the agent (owner decision 2026-10-15)."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
AGENT_DIR = REPO_ROOT / "agent"
ROUTING_YAML = AGENT_DIR / "rules" / "routing.yaml"
