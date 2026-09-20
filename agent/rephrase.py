"""Grounded rephrase (CLAUDE.md rule 2/7): the LLM sees exactly one approved KB answer and
may only say it differently. A post-check rejects anything that adds digits,
percentages, guarantee language or claims absent from the source; on rejection or any
LLM failure the verbatim answer is spoken instead. needs_review entries never get here
(the controller refuses to speak them at all).

OPT-IN, OFF BY DEFAULT (AGENT_REPHRASE=1 / `--rephrase`). Not validated for production:
the post-check is lexical and cannot judge meaning — on qwen3.5:0.8b it let a meaning
shift through on Q79. Enabling it requires an offline semantic judge on the 9B model
(docs/DECISIONS.md, 2026-09-18). Without a backend the answer is returned verbatim.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from agent.kb import KBHit, stem
from agent.lang import get_pack
from agent.llm import ChatBackend, LLMError, structured
from agent.llm.prompts import RephraseOut, rephrase_prompt

_NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)?")
_WORD_RE = re.compile(r"[^\W\d_]+", re.UNICODE)
# Guarantee / outcome language the agent must never add (rule 8); allowed only when the
# source itself contains the same stem (e.g. Q9's "гарантии").
_FORBIDDEN_STEMS_RU = (
    "гарант",
    "обязательн",
    "точн",
    "стопроцент",
    "забеременеет",
    "вылеч",
    "излеч",
    "наверняк",
)
# Share of output content stems that may be new relative to the source before the
# output counts as "claims not in the source". Paraphrase synonyms and the crude stemmer
# cost ~30-40 % on honest rewordings; invented claims score near 100 %.
NOVELTY_LIMIT = 0.5


@dataclass(frozen=True)
class RephraseResult:
    text: str
    used_llm: bool
    rejected_reason: str | None = None


def _numbers(text: str) -> set[str]:
    return {n.replace(",", ".") for n in _NUMBER_RE.findall(text)}


def _stems(text: str, lang: str) -> set[str]:
    stop = get_pack(lang).stopwords
    return {stem(w) for w in _WORD_RE.findall(text) if w.lower() not in stop and len(w) > 2}


def check_rephrase(source: str, candidate: str, lang: str) -> str | None:
    """None when the candidate is acceptable, otherwise the reason it is not."""
    if not candidate.strip():
        return "empty"
    if "%" in candidate and "%" not in source:
        return "adds a percentage"
    new_numbers = _numbers(candidate) - _numbers(source)
    if new_numbers:
        return f"adds numbers {sorted(new_numbers)}"
    source_lower = source.lower()
    for forbidden in _FORBIDDEN_STEMS_RU:
        if forbidden in candidate.lower() and forbidden not in source_lower:
            return f"adds guarantee language ({forbidden})"
    src, out = _stems(source, lang), _stems(candidate, lang)
    if out:
        novelty = len(out - src) / len(out)
        if novelty > NOVELTY_LIMIT:
            return f"too much new content ({novelty:.0%} of stems not in source)"
    return None


def rephrase(hit: KBHit, lang: str, backend: ChatBackend | None) -> RephraseResult:
    """Spoken text for a KB answer. Verbatim when there is no backend or the output fails
    the post-check."""
    if hit.needs_review or not hit.active:
        raise ValueError(f"Q{hit.number} is not approved for speaking")
    if backend is None:
        return RephraseResult(hit.answer, used_llm=False)
    system, user = rephrase_prompt(hit.answer, lang)
    try:
        out = structured(backend, system=system, user=user, schema=RephraseOut, retries=1)
    except LLMError as exc:
        return RephraseResult(hit.answer, used_llm=False, rejected_reason=f"llm error: {exc}")
    reason = check_rephrase(hit.answer, out.text, lang)
    if reason:
        return RephraseResult(hit.answer, used_llm=False, rejected_reason=reason)
    return RephraseResult(out.text.strip(), used_llm=True)
