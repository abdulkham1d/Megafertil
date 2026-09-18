"""WER / CER on normalised text, via jiwer (standard, well-tested implementation)."""

from __future__ import annotations

from dataclasses import dataclass

import jiwer

from bench.config import Lang
from bench.text_norm import normalize


@dataclass(frozen=True)
class Score:
    wer: float
    cer: float
    ref_norm: str
    hyp_norm: str
    substitutions: int
    deletions: int
    insertions: int


def score(reference: str, hypothesis: str, lang: Lang) -> Score:
    ref = normalize(reference, lang)
    hyp = normalize(hypothesis, lang)
    if not ref:
        raise ValueError("reference normalises to an empty string")
    if not hyp:
        # jiwer rejects an empty hypothesis; an empty transcript is a total miss.
        n_words = len(ref.split())
        return Score(1.0, 1.0, ref, hyp, 0, n_words, 0)
    words = jiwer.process_words(ref, hyp)
    return Score(
        wer=words.wer,
        cer=jiwer.cer(ref, hyp),
        ref_norm=ref,
        hyp_norm=hyp,
        substitutions=words.substitutions,
        deletions=words.deletions,
        insertions=words.insertions,
    )


def _prepare(pairs: list[tuple[str, str]], lang: Lang) -> tuple[list[str], list[str]]:
    refs = [normalize(r, lang) for r, _ in pairs]
    # jiwer cannot score an empty hypothesis string; a placeholder token that can never
    # match a real word keeps the edit count equal to the reference length.
    hyps = [normalize(h, lang) or "<empty>" for _, h in pairs]
    return refs, hyps


def corpus_wer(pairs: list[tuple[str, str]], lang: Lang) -> float:
    """Corpus-level WER (total edits / total reference words), the number reported in tables."""
    if not pairs:
        return float("nan")
    refs, hyps = _prepare(pairs, lang)
    return jiwer.wer(refs, hyps)


def corpus_cer(pairs: list[tuple[str, str]], lang: Lang) -> float:
    if not pairs:
        return float("nan")
    refs, hyps = _prepare(pairs, lang)
    return jiwer.cer(refs, hyps)
