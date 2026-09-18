from __future__ import annotations

import pytest

from bench.numbers import expand_digits, uz_int_to_words


@pytest.mark.parametrize(
    ("n", "words"),
    [
        (0, "nol"),
        (7, "yetti"),
        (10, "o'n"),
        (12, "o'n ikki"),
        (35, "o'ttiz besh"),
        (36, "o'ttiz olti"),
        (100, "yuz"),
        (180, "bir yuz sakson"),
        (200, "ikki yuz"),
        (250, "ikki yuz ellik"),
        (400, "to'rt yuz"),
        (1000, "ming"),
        (2024, "ikki ming yigirma to'rt"),
        (12_500, "o'n ikki ming besh yuz"),
        (1500, "bir ming besh yuz"),
        (101, "bir yuz bir"),
    ],
)
def test_uz_int_to_words(n: int, words: str) -> None:
    assert uz_int_to_words(n) == words


def test_uz_out_of_range() -> None:
    with pytest.raises(ValueError):
        uz_int_to_words(1_000_000)


def test_expand_ru() -> None:
    assert expand_digits("мне 36 лет", "ru") == "мне тридцать шесть лет"


def test_expand_uz() -> None:
    assert expand_digits("men 35 yoshdaman", "uz") == "men o'ttiz besh yoshdaman"


def test_expand_decimal_splits_on_separator() -> None:
    assert expand_digits("АМГ 0.8", "ru") == "АМГ ноль восемь"
    assert expand_digits("AMG 0,9", "uz") == "AMG nol to'qqiz"


def test_expand_leaves_out_of_range_uz_numbers() -> None:
    assert expand_digits("1234567", "uz") == "1234567"
