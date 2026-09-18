"""Transcript normalisation applied to BOTH reference and hypothesis before WER/CER.

Steps, in order:
1. lowercase, unify the many apostrophe code points used for Uzbek oʻ / gʻ / ta'sir
2. uz: transliterate Cyrillic -> Latin so the score is script-invariant
   ru: fold ё -> е (models are inconsistent about ё)
3. expand digits to words in the phrase language
4. drop punctuation (an apostrophe inside a word is kept: o'n, g'ov, ta'sir)
5. collapse whitespace
"""

from __future__ import annotations

import re

from bench.config import Lang
from bench.numbers import expand_digits
from bench.uz_translit import cyrillic_to_latin

_APOSTROPHES = "ʻʼ’‘`´ʹ′"
_APOSTROPHE_RE = re.compile(f"[{re.escape(_APOSTROPHES)}]")
# Keep letters (any script), digits, whitespace and apostrophes; everything else -> space.
_NON_WORD_RE = re.compile(r"[^\w\s']", flags=re.UNICODE)
_UNDERSCORE_RE = re.compile(r"_")
# An apostrophe that is not between two letters is punctuation, not part of a word.
_STRAY_APOSTROPHE_RE = re.compile(r"(?<![^\W\d_])'|'(?![^\W\d_])")
_WS_RE = re.compile(r"\s+")


def unify_apostrophes(text: str) -> str:
    return _APOSTROPHE_RE.sub("'", text)


def normalize(text: str, lang: Lang) -> str:
    t = unify_apostrophes(text.strip().lower())
    if lang == "uz":
        t = cyrillic_to_latin(t)
    else:
        t = t.replace("ё", "е")
    t = expand_digits(t, lang)
    t = _NON_WORD_RE.sub(" ", t)
    t = _UNDERSCORE_RE.sub(" ", t)
    t = _STRAY_APOSTROPHE_RE.sub(" ", t)
    return _WS_RE.sub(" ", t).strip()
