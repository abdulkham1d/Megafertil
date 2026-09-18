"""Digit -> word expansion for WER scoring.

References are written with numbers in words (that is how people speak). Whisper-family
models usually emit digits. Expanding digits on both sides before scoring stops
"36" vs "тридцать шесть" from counting as an error, which would otherwise dominate
WER on a 20-phrase set. Integers only; decimals are split on the separator and each
part is expanded ("0.8" -> "ноль восемь"), which is an approximation and is noted in
docs/DECISIONS.md.
"""

from __future__ import annotations

import re

from num2words import num2words

from bench.config import Lang

_UZ_UNITS = ("nol", "bir", "ikki", "uch", "to'rt", "besh", "olti", "yetti", "sakkiz", "to'qqiz")
_UZ_TENS = (
    "",
    "o'n",
    "yigirma",
    "o'ttiz",
    "qirq",
    "ellik",
    "oltmish",
    "yetmish",
    "sakson",
    "to'qson",
)

_INT_RE = re.compile(r"\d+")
_DECIMAL_SEP_RE = re.compile(r"(?<=\d)[.,](?=\d)")


def uz_int_to_words(n: int) -> str:
    """0..999_999 in Uzbek. Grammar is regular: <thousands> ming <hundreds> yuz <tens> <unit>."""
    if n < 0 or n > 999_999:
        raise ValueError(f"out of supported range: {n}")
    if n < 10:
        return _UZ_UNITS[n]
    parts: list[str] = []
    thousands, rest = divmod(n, 1000)
    if thousands:
        bare = thousands == 1 and rest == 0  # exactly 1000 is "ming", 1500 is "bir ming besh yuz"
        parts.append("ming" if bare else f"{uz_int_to_words(thousands)} ming")
    hundreds, rest = divmod(rest, 100)
    if hundreds:
        bare = hundreds == 1 and rest == 0  # exactly 100 is "yuz", 180 is "bir yuz sakson"
        parts.append("yuz" if bare else f"{_UZ_UNITS[hundreds]} yuz")
    tens, units = divmod(rest, 10)
    if tens:
        parts.append(_UZ_TENS[tens])
    if units:
        parts.append(_UZ_UNITS[units])
    return " ".join(parts)


def int_to_words(n: int, lang: Lang) -> str:
    if lang == "uz":
        return uz_int_to_words(n)
    return num2words(n, lang="ru")


def expand_digits(text: str, lang: Lang) -> str:
    """Replace every integer token with its spoken form. Out-of-range numbers are left as-is."""
    text = _DECIMAL_SEP_RE.sub(" ", text)

    def repl(m: re.Match[str]) -> str:
        value = int(m.group(0))
        try:
            return int_to_words(value, lang)
        except (ValueError, NotImplementedError):
            return m.group(0)

    return _INT_RE.sub(repl, text)
