from __future__ import annotations

import math

import pytest

from bench.metrics import corpus_cer, corpus_wer, score


def test_perfect() -> None:
    s = score("Сколько капсул в упаковке?", "сколько капсул в упаковке", "ru")
    assert s.wer == 0.0 and s.cer == 0.0


def test_one_substitution_of_five_words() -> None:
    s = score("один два три четыре пять", "один два три четыре шесть", "ru")
    assert s.wer == pytest.approx(0.2)
    assert (s.substitutions, s.deletions, s.insertions) == (1, 0, 0)


def test_empty_hypothesis_is_total_miss() -> None:
    s = score("salom dunyo", "", "uz")
    assert s.wer == 1.0 and s.cer == 1.0 and s.deletions == 2


def test_empty_reference_rejected() -> None:
    with pytest.raises(ValueError):
        score("...", "x", "ru")


def test_script_invariance_uz() -> None:
    assert score("o'ttiz besh", "ўттиз беш", "uz").wer == 0.0


def test_digit_invariance_ru() -> None:
    assert score("мне тридцать шесть лет", "мне 36 лет", "ru").wer == 0.0


def test_corpus_wer_weights_by_length() -> None:
    pairs = [("a b c d", "a b c x"), ("e f", "e f")]  # 1 error / 6 words
    assert corpus_wer(pairs, "ru") == pytest.approx(1 / 6)
    assert corpus_cer(pairs, "ru") > 0


def test_corpus_wer_empty_hypothesis_counts_as_deletions() -> None:
    assert corpus_wer([("a b", "")], "ru") == pytest.approx(1.0)


def test_corpus_empty_input_is_nan() -> None:
    assert math.isnan(corpus_wer([], "ru"))
    assert math.isnan(corpus_cer([], "uz"))
