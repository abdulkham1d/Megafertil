"""Hybrid KB retrieval: pgvector cosine on question embeddings + PostgreSQL full-text
lexemes, fused into one confidence score in [0, 1].

Score semantics (the agent's thresholds in CLAUDE.md section 8 apply to `score`):
    vec   = clip((cosine - COS_LO) / (COS_HI - COS_LO), 0, 1)
            e5 cosines cluster in a narrow band (unrelated ≈ 0.80–0.88, same question
            ≈ 0.94–0.99); this maps that band onto 0..1 (calibration: docs/DECISIONS.md)
    lex   = IDF-weighted harmonic mean of query coverage and question coverage over
            PostgreSQL lexemes (`to_tsvector('russian', …)` / `websearch_to_tsquery`), so
            a query that matches half of a KB question lands mid-scale, and brand words
            that appear in hundreds of questions barely count
    score = 1 - (1 - vec) * (1 - lex)   noisy-OR: either signal alone can carry a match

`ts_rank` is deliberately not used: it compresses partial matches (three of three
lexemes → 0.09, six of six → 0.78), which no single saturation constant can undo.

Only speakable entries (active and not needs_review) are searched by default: an entry
awaiting the client's approval must never be answered from (rule 7), so it is treated
as absent and the caller's question escalates if nothing approved matches. In Uzbek the
entry additionally needs `uz_status = approved` (rule 11: never a draft).
"""

from __future__ import annotations

import math
import re
import time
from collections.abc import Callable
from dataclasses import dataclass

from django.conf import settings
from django.db import connection
from pgvector.django import CosineDistance

from kb.models import KBEmbedding, KBEntry

VEC_CANDIDATES = 10
LEX_CANDIDATES = 10
_LEXEME_RE = re.compile(r"'((?:[^']|'')+)'")
_INDEX_TTL_S = 60.0


@dataclass(frozen=True)
class Hit:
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
    vec_score: float
    fts_score: float
    cosine: float | None = None  # raw e5 cosine when the entry was a vector candidate
    uz_status: str = "missing"


def scale_cosine(cosine: float) -> float:
    lo, hi = settings.KB_RETRIEVAL_COS_LO, settings.KB_RETRIEVAL_COS_HI
    return max(0.0, min(1.0, (cosine - lo) / (hi - lo)))


def fuse(vec: float, lex: float) -> float:
    return 1.0 - (1.0 - vec) * (1.0 - lex)


def parse_lexemes(tsvector_text: str) -> frozenset[str]:
    """'мег':4 'нужн':1  ->  {'мег', 'нужн'}  (also works on a tsquery's text form)."""
    return frozenset(m.group(1).replace("''", "'") for m in _LEXEME_RE.finditer(tsvector_text))


# ------------------------------------------------------------------ lexical index
class LexemeIndex:
    """Lexemes of every speakable question in one language, with IDF weights."""

    def __init__(self, docs: dict[int, frozenset[str]]):
        self.docs = docs
        df: dict[str, int] = {}
        for lexemes in docs.values():
            for lexeme in lexemes:
                df[lexeme] = df.get(lexeme, 0) + 1
        n = max(1, len(docs))
        self.idf = {lex: math.log((n + 1) / (c + 0.5)) for lex, c in df.items()}
        self._unseen = math.log(n + 1)

    def weight(self, lexemes: frozenset[str]) -> float:
        return sum(self.idf.get(lex, self._unseen) for lex in lexemes)

    def score(self, query: frozenset[str], entry_id: int) -> float:
        doc = self.docs.get(entry_id, frozenset())
        if not query or not doc:
            return 0.0
        overlap = self.weight(query & doc)
        if overlap == 0:
            return 0.0
        qc = overlap / self.weight(query)
        dc = overlap / self.weight(doc)
        return 2 * qc * dc / (qc + dc)

    def rank(self, query: frozenset[str], top_k: int) -> dict[int, float]:
        scored = [(entry_id, self.score(query, entry_id)) for entry_id in self.docs]
        scored = [(i, s) for i, s in scored if s > 0]
        scored.sort(key=lambda pair: (-pair[1], pair[0]))
        return dict(scored[:top_k])


_index_cache: dict[tuple[str, bool], tuple[float, LexemeIndex]] = {}


def _fts_config(lang: str) -> str:
    return settings.KB_FTS_CONFIG.get(lang, "simple")


def lexeme_index(lang: str, include_review: bool = False) -> LexemeIndex:
    key = (lang, include_review)
    cached = _index_cache.get(key)
    if cached and time.monotonic() - cached[0] < _INDEX_TTL_S:
        return cached[1]
    review_clause = "" if include_review else " AND NOT needs_review"
    lang_clause = " AND uz_status = 'approved'" if lang == "uz" else ""
    field = f"question_{lang}"
    with connection.cursor() as cur:
        cur.execute(
            f"SELECT id, to_tsvector(%s, {field})::text FROM kb_kbentry "
            f"WHERE active{review_clause}{lang_clause} AND {field} <> ''",
            [_fts_config(lang)],
        )
        docs = {row[0]: parse_lexemes(row[1]) for row in cur.fetchall()}
    index = LexemeIndex(docs)
    _index_cache[key] = (time.monotonic(), index)
    return index


def invalidate_lexeme_index() -> None:
    _index_cache.clear()


def query_lexemes(query: str, lang: str) -> frozenset[str]:
    with connection.cursor() as cur:
        cur.execute("SELECT websearch_to_tsquery(%s, %s)::text", [_fts_config(lang), query])
        return parse_lexemes(cur.fetchone()[0] or "")


# ------------------------------------------------------------------ candidates
def vector_candidates(
    query_vector: list[float], lang: str, include_review: bool
) -> dict[int, float]:
    """-> {entry_id: cosine similarity}"""
    qs = KBEmbedding.objects.filter(lang=lang, entry__active=True)
    if not include_review:
        qs = qs.filter(entry__needs_review=False)
    if lang == "uz":
        qs = qs.filter(entry__uz_status="approved")
    rows = (
        qs.annotate(distance=CosineDistance("vector", query_vector))
        .order_by("distance")
        .values_list("entry_id", "distance")[:VEC_CANDIDATES]
    )
    return {entry_id: 1.0 - float(distance) for entry_id, distance in rows}


def lexical_candidates(query: str, lang: str, include_review: bool) -> dict[int, float]:
    """-> {entry_id: lexical coverage score in [0, 1]}"""
    return lexeme_index(lang, include_review).rank(query_lexemes(query, lang), LEX_CANDIDATES)


def search(
    query: str,
    lang: str = "ru",
    top_k: int = 3,
    *,
    include_review: bool = False,
    embedder: Callable[[str], list[float]] | None = None,
) -> list[Hit]:
    if not query.strip():
        return []
    if embedder is None:
        from kb.embeddings import embed_one

        embedder = embed_one
    vec = vector_candidates(embedder(query), lang, include_review)
    lex = lexical_candidates(query, lang, include_review)
    ids = set(vec) | set(lex)
    if not ids:
        return []
    entries = {e.id: e for e in KBEntry.objects.filter(id__in=ids)}
    hits = []
    for entry_id in ids:
        e = entries[entry_id]
        v = scale_cosine(vec[entry_id]) if entry_id in vec else 0.0
        f = lex.get(entry_id, 0.0)
        hits.append(
            Hit(
                entry_id=e.id,
                number=e.number,
                lang=lang,
                question=getattr(e, f"question_{lang}") or e.question_ru,
                answer=getattr(e, f"answer_{lang}") or "",
                section=e.section,
                risk_tier=e.risk_tier,
                needs_review=e.needs_review,
                active=e.active,
                score=round(fuse(v, f), 4),
                vec_score=round(v, 4),
                fts_score=round(f, 4),
                cosine=round(vec[entry_id], 4) if entry_id in vec else None,
                uz_status=e.uz_status,
            )
        )
    hits.sort(key=lambda h: (-h.score, h.number))
    return hits[:top_k]
