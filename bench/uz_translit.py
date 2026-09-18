"""Uzbek Cyrillic -> Latin transliteration (1995 Latin alphabet).

Used only to make STT scoring script-invariant: a model that outputs Cyrillic Uzbek
is not penalised against a Latin reference. Russian letters that do not exist in
Uzbek Cyrillic (shcha, yery, soft sign) are mapped deterministically so that mixed
utterances transliterate the same way on both sides of the comparison.
"""

from __future__ import annotations

_SIMPLE = {
    "а": "a",
    "б": "b",
    "в": "v",
    "г": "g",
    "д": "d",
    "ё": "yo",
    "ж": "j",
    "з": "z",
    "и": "i",
    "й": "y",
    "к": "k",
    "л": "l",
    "м": "m",
    "н": "n",
    "о": "o",
    "п": "p",
    "р": "r",
    "с": "s",
    "т": "t",
    "у": "u",
    "ф": "f",
    "х": "x",
    "ц": "ts",
    "ч": "ch",
    "ш": "sh",
    "щ": "sh",
    "ъ": "'",
    "ы": "i",
    "ь": "",
    "э": "e",
    "ю": "yu",
    "я": "ya",
    "ў": "o'",
    "қ": "q",
    "ғ": "g'",
    "ҳ": "h",
}
_VOWELS = set("аеёиоуэюяўАЕЁИОУЭЮЯЎ")


def _map_e(text: str, i: int) -> str:
    """Cyrillic е is 'ye' at word start, after a vowel or after ъ/ь; 'e' elsewhere."""
    at_word_start = i == 0 or not text[i - 1].isalpha()
    if at_word_start or text[i - 1] in _VOWELS or text[i - 1] in "ъьЪЬ":
        return "ye"
    return "e"


def cyrillic_to_latin(text: str) -> str:
    out: list[str] = []
    for i, ch in enumerate(text):
        lower = ch.lower()
        if lower == "е":
            piece = _map_e(text, i)
        elif lower in _SIMPLE:
            piece = _SIMPLE[lower]
        else:
            out.append(ch)
            continue
        out.append(piece.capitalize() if ch.isupper() and piece else piece)
    return "".join(out)
