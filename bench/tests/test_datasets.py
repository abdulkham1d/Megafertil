from __future__ import annotations

import pytest
from pydantic import ValidationError

from bench.datasets import Phrase, TTSAnswer, load_phrases, load_tts_answers


def test_phrase_set_shape() -> None:
    ps = load_phrases()
    assert len(ps.by_lang("uz")) == 10
    assert len(ps.by_lang("ru")) == 10
    assert len({p.id for p in ps.phrases}) == 20


def test_every_required_domain_term_is_covered_per_language() -> None:
    ps = load_phrases()
    for lang, terms in ps.required_terms.items():
        corpus = " ".join(p.text.lower() for p in ps.by_lang(lang))
        missing = [t for t in terms if t.lower() not in corpus]
        assert not missing, f"{lang}: domain terms missing from phrases: {missing}"


def test_mixed_phrases_are_uzbek_and_one_switches_script() -> None:
    ps = load_phrases()
    mixed = [p for p in ps.phrases if p.mixed]
    assert len(mixed) >= 2
    assert all(p.lang == "uz" for p in mixed)

    def both_scripts(text: str) -> bool:
        cyr = any("Ѐ" <= ch <= "ӿ" for ch in text)
        lat = any("a" <= ch.lower() <= "z" for ch in text)
        return cyr and lat

    # at least one clause-level switch (Russian sentence + Uzbek sentence); the other
    # may be lexical mixing (Russian loanwords spelled the Uzbek way, all Latin)
    assert any(both_scripts(p.text) for p in mixed)


def test_reference_transcripts_have_no_digits() -> None:
    with pytest.raises(ValidationError):
        Phrase(id="ru_99", lang="ru", text="мне 36 лет")


def test_phrase_id_pattern() -> None:
    with pytest.raises(ValidationError):
        Phrase(id="en_01", lang="ru", text="x")


def test_tts_answers_shape() -> None:
    aset = load_tts_answers()
    assert len(aset.answers) == 10
    for a in aset.answers:
        assert a.id == f"kb_{a.kb_number:03d}"
        # the spoken forms are what the agent feeds to TTS: no digits, no symbols
        assert not any(ch.isdigit() for ch in a.ru_spoken), a.id
        assert not any(ch.isdigit() for ch in a.uz_spoken), a.id
        assert "%" not in a.ru_spoken and "°" not in a.ru_spoken, a.id


def test_text_for_lang() -> None:
    a = TTSAnswer(
        id="kb_001",
        kb_number=1,
        topic="t",
        ru="1 капсула",
        ru_spoken="одна капсула",
        uz_spoken="bitta kapsula",
    )
    assert a.text_for("ru") == "одна капсула"
    assert a.text_for("ru", raw=True) == "1 капсула"
    assert a.text_for("uz") == "bitta kapsula"
