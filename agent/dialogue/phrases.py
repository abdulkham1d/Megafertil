"""Loader for agent/dialogue/phrases.yaml with per-language lookup."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

from agent.config import PHRASES_YAML

LANGS = ("ru", "uz")


class Phrases:
    def __init__(self, data: dict, lang: str):
        self._data = data
        self.lang = lang

    def _pick(self, node: dict) -> str:
        if self.lang in node:
            return node[self.lang]
        raise KeyError(f"phrase has no {self.lang!r} text: {node}")

    def get(self, key: str, **fmt) -> str:
        text = self._pick(self._data[key])
        return text.format(**fmt) if fmt else text

    def question(self, fact_key: str) -> str:
        return self._pick(self._data["intake_questions"][fact_key])

    def verdict_intro(self, verdict: str) -> str:
        return self._pick(self._data["verdict_intro"][verdict])

    def specialist_intro(self, hint: str) -> str:
        """Hard-stop opening line per specialist hint (andrologist | reproductologist | none)."""
        return self._pick(self._data["specialist_intro"][hint])

    def pick(self, key: str, index: int) -> str:
        """One of several equivalent phrasings, rotated deterministically by `index`."""
        options = self._pick(self._data[key])
        if isinstance(options, str):
            return options
        return options[index % len(options)]

    @property
    def question_keys(self) -> tuple[str, ...]:
        return tuple(self._data["intake_questions"])


@lru_cache(maxsize=4)
def _load(path: str) -> dict:
    with Path(path).open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_phrases(lang: str, path: Path = PHRASES_YAML) -> Phrases:
    return Phrases(_load(str(path)), lang)
