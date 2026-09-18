"""KB access for the agent: search speakable entries, fetch one by number.

Two implementations of the same protocol:
- HttpKB      production: the CRM's hybrid pgvector + full-text search (crm/kb/retrieval.py)
- InMemoryKB  tests/offline: kb/entries.json with a deterministic lexical scorer whose
              scores live on the same [0, 1] scale, so section-8 thresholds apply

Both only ever return speakable entries (active, not needs_review) unless asked
otherwise — rule 7 is enforced at the source, and again by the controller.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import httpx

from agent.config import ENTRIES_JSON
from agent.lang import get_pack


@dataclass(frozen=True)
class KBHit:
    entry_id: int
    number: int
    lang: str
    question: str
    answer: str
    section: str
    risk_tier: int
    needs_review: bool
    active: bool
    score: float

    @property
    def speakable(self) -> bool:
        return self.active and not self.needs_review and bool(self.answer)


class KBSearch(Protocol):
    def search(self, query: str, lang: str, top_k: int = 3) -> list[KBHit]: ...

    def get(self, number: int, lang: str) -> KBHit | None: ...

    def has_language(self, lang: str) -> bool: ...


# ------------------------------------------------------------------- lexical scorer
_WORD_RE = re.compile(r"[^\W\d_]+", re.UNICODE)
_SUFFIXES = (
    "иями",
    "ями",
    "ами",
    "ого",
    "его",
    "ому",
    "ему",
    "ыми",
    "ими",
    "ешь",
    "ете",
    "ует",
    "ов",
    "ев",
    "ей",
    "ой",
    "ый",
    "ий",
    "ая",
    "яя",
    "ое",
    "ее",
    "ые",
    "ие",
    "ах",
    "ях",
    "ом",
    "ем",
    "ам",
    "ям",
    "ым",
    "им",
    "ых",
    "их",
    "ую",
    "юю",
    "ею",
    "ть",
    "ла",
    "ли",
    "ло",
    "ет",
    "ут",
    "ют",
    "ат",
    "ят",
    "у",
    "ю",
    "а",
    "я",
    "о",
    "е",
    "ы",
    "и",
    "ь",
    "й",
)


def stem(word: str) -> str:
    """Crude suffix stripping, enough to match inflected Russian forms."""
    w = word.lower().replace("ё", "е")
    for suffix in _SUFFIXES:
        if len(w) - len(suffix) >= 4 and w.endswith(suffix):
            return w[: -len(suffix)]
    return w


def tokens(text: str, stopwords: frozenset[str]) -> list[str]:
    return [stem(w) for w in _WORD_RE.findall(text) if w.lower() not in stopwords and len(w) > 1]


class LexicalIndex:
    """IDF-weighted overlap, harmonic mean of query coverage and document coverage:
    a query that matches only half of a KB question lands in the clarify band."""

    def __init__(self, docs: dict[int, str], stopwords: frozenset[str]):
        self.stopwords = stopwords
        self.doc_tokens = {key: set(tokens(text, stopwords)) for key, text in docs.items()}
        df = Counter(t for toks in self.doc_tokens.values() for t in toks)
        n = max(1, len(docs))
        self.idf = {t: math.log((n + 1) / (c + 0.5)) for t, c in df.items()}

    def _weight(self, toks: set[str]) -> float:
        unseen = math.log(len(self.doc_tokens) + 1)
        return sum(self.idf.get(t, unseen) for t in toks)

    def score(self, query: str, key: int) -> float:
        q = set(tokens(query, self.stopwords))
        d = self.doc_tokens[key]
        if not q or not d:
            return 0.0
        overlap = self._weight(q & d)
        if overlap == 0:
            return 0.0
        query_cov = overlap / self._weight(q)
        doc_cov = overlap / self._weight(d)
        return round(2 * query_cov * doc_cov / (query_cov + doc_cov), 4)

    def rank(self, query: str, top_k: int) -> list[tuple[int, float]]:
        scored = [(key, self.score(query, key)) for key in self.doc_tokens]
        scored = [(k, s) for k, s in scored if s > 0]
        scored.sort(key=lambda kv: (-kv[1], kv[0]))
        return scored[:top_k]


class InMemoryKB:
    def __init__(self, entries: list[dict], lang_packs: tuple[str, ...] = ("ru",)):
        self.entries = {int(e["number"]): e for e in entries}
        self._indexes: dict[str, LexicalIndex] = {}
        for lang in lang_packs:
            docs = {
                n: e[f"question_{lang}"]
                for n, e in self.entries.items()
                if e.get(f"question_{lang}") and e.get("active", True) and not e.get("needs_review")
            }
            if docs:
                self._indexes[lang] = LexicalIndex(docs, get_pack(lang).stopwords)

    @classmethod
    def from_json(cls, path: Path = ENTRIES_JSON) -> InMemoryKB:
        return cls(json.loads(path.read_text(encoding="utf-8")))

    def _hit(self, number: int, lang: str, score: float) -> KBHit:
        e = self.entries[number]
        return KBHit(
            entry_id=e.get("id") or number,
            number=number,
            lang=lang,
            question=e.get(f"question_{lang}") or e["question_ru"],
            answer=e.get(f"answer_{lang}") or "",
            section=e.get("section", ""),
            risk_tier=int(e.get("risk_tier", 2)),
            needs_review=bool(e.get("needs_review")),
            active=bool(e.get("active", True)),
            score=score,
        )

    def has_language(self, lang: str) -> bool:
        return lang in self._indexes

    def search(self, query: str, lang: str, top_k: int = 3) -> list[KBHit]:
        index = self._indexes.get(lang)
        if index is None:
            return []
        return [self._hit(n, lang, s) for n, s in index.rank(query, top_k)]

    def get(self, number: int, lang: str) -> KBHit | None:
        return self._hit(number, lang, 1.0) if number in self.entries else None


class HttpKB:
    def __init__(
        self, base_url: str, token: str, client: httpx.Client | None = None, timeout_s: float = 30
    ):
        self.base_url = base_url.rstrip("/")
        self._client = client or httpx.Client(timeout=timeout_s)
        self._headers = {"Authorization": f"Bearer {token}"}

    def _hit(self, d: dict, lang: str) -> KBHit:
        return KBHit(
            entry_id=d.get("entry_id") or d["id"],
            number=d["number"],
            lang=lang,
            question=d.get("question") or d.get(f"question_{lang}") or d.get("question_ru", ""),
            answer=d.get("answer") if "answer" in d else (d.get(f"answer_{lang}") or ""),
            section=d.get("section", ""),
            risk_tier=int(d.get("risk_tier", 2)),
            needs_review=bool(d.get("needs_review")),
            active=bool(d.get("active", True)),
            score=float(d.get("score", 1.0)),
        )

    def has_language(self, lang: str) -> bool:
        r = self._client.get(f"{self.base_url}/api/kb/status", headers=self._headers)
        r.raise_for_status()
        return r.json()["languages"].get(lang, 0) > 0

    def search(self, query: str, lang: str, top_k: int = 3) -> list[KBHit]:
        r = self._client.post(
            f"{self.base_url}/api/kb/search",
            json={"query": query, "lang": lang, "top_k": top_k},
            headers=self._headers,
        )
        r.raise_for_status()
        return [self._hit(d, lang) for d in r.json()]

    def get(self, number: int, lang: str) -> KBHit | None:
        r = self._client.get(f"{self.base_url}/api/kb/entries/{number}", headers=self._headers)
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return self._hit(r.json(), lang)
