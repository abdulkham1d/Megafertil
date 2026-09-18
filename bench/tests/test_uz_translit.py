from __future__ import annotations

import pytest

from bench.uz_translit import cyrillic_to_latin


@pytest.mark.parametrize(
    ("cyr", "lat"),
    [
        ("салом", "salom"),
        ("ўзбек", "o'zbek"),
        ("қўшиқ", "qo'shiq"),
        ("ғалаба", "g'alaba"),
        ("ҳомила", "homila"),
        ("чиқди", "chiqdi"),
        ("шифокор", "shifokor"),
        ("ер", "yer"),  # е at word start -> ye
        ("мен", "men"),  # е after consonant -> e
        ("оила", "oila"),
        ("Тошкент", "Toshkent"),
        ("Ер", "Yer"),  # capitalisation preserved
        ("ёш", "yosh"),
        ("цех", "tsex"),
        ("объект", "ob'yekt"),  # ъ -> tutuq belgisi, е after it counts as word-internal
    ],
)
def test_pairs(cyr: str, lat: str) -> None:
    assert cyrillic_to_latin(cyr) == lat


def test_latin_and_digits_pass_through() -> None:
    assert cyrillic_to_latin("Mega Fertil 36 AMG") == "Mega Fertil 36 AMG"


def test_russian_letters_are_total() -> None:
    # Every Russian letter maps to something; mixed utterances must not leak Cyrillic.
    out = cyrillic_to_latin("здравствуйте, щи, мыло, объявление, семья")
    assert not any("Ѐ" <= ch <= "ӿ" for ch in out)
