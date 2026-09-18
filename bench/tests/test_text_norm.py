from __future__ import annotations

from bench.text_norm import normalize, unify_apostrophes


def test_unify_apostrophes() -> None:
    assert unify_apostrophes("oʻzbek gʻov taʼsir o’n o`n") == "o'zbek g'ov ta'sir o'n o'n"


def test_uz_latin_reference_and_cyrillic_hypothesis_match() -> None:
    ref = "Men o'ttiz besh yoshdaman, AMG ko'rsatkichim past."
    hyp = "Мен ўттиз беш ёшдаман, АМГ кўрсаткичим паст."
    assert normalize(ref, "uz") == normalize(hyp, "uz")


def test_uz_digits_and_case_and_punct() -> None:
    assert normalize("Men 35 yoshdaman!", "uz") == "men o'ttiz besh yoshdaman"


def test_ru_yo_and_digits() -> None:
    assert normalize("Ещё 12 месяцев.", "ru") == "еще двенадцать месяцев"


def test_stray_apostrophes_are_dropped_but_word_internal_kept() -> None:
    assert normalize("'salom' o'n ta'sir", "uz") == "salom o'n ta'sir"


def test_whitespace_collapsed() -> None:
    assert normalize("  a   b \n c ", "ru") == "a b c"


def test_dashes_and_symbols_become_spaces() -> None:
    assert normalize("20–30 минут, 25°C", "ru") == "двадцать тридцать минут двадцать пять c"
