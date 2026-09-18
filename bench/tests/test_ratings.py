from __future__ import annotations

import pytest

from bench.tts.ratings import Rating, load_ratings, parse_rows, summarise

HEADER = "listener,candidate,lang,answer_id,score,comment\n"


def _row(listener="L1", candidate="navoiy", lang="uz", answer_id="kb_003", score="4", comment=""):
    return dict(
        listener=listener,
        candidate=candidate,
        lang=lang,
        answer_id=answer_id,
        score=score,
        comment=comment,
    )


def test_parse_ok() -> None:
    r = parse_rows([_row(comment=" nice ")])[0]
    assert r == Rating("L1", "navoiy", "uz", "kb_003", 4, "nice")


@pytest.mark.parametrize(
    "bad", [_row(score="6"), _row(score="0"), _row(score="x"), _row(lang="en"), _row(listener="")]
)
def test_parse_rejects(bad) -> None:
    with pytest.raises(ValueError):
        parse_rows([bad])


def test_summarise_groups_and_counts_listeners() -> None:
    ratings = parse_rows(
        [
            _row("L1", score="4"),
            _row("L2", score="2"),
            _row("L3", score="3"),
            _row("L1", candidate="piper_ru_denis", lang="ru", score="5"),
        ]
    )
    summaries = {(s.candidate, s.lang): s for s in summarise(ratings)}
    uz = summaries[("navoiy", "uz")]
    assert (
        uz.mean == pytest.approx(3.0) and uz.n_ratings == 3 and uz.n_listeners == 3 and uz.complete
    )
    ru = summaries[("piper_ru_denis", "ru")]
    assert ru.n_listeners == 1 and not ru.complete and ru.stdev == 0.0


def test_load_missing_file(tmp_path) -> None:
    assert load_ratings(tmp_path / "none.csv") == []


def test_load_checks_header(tmp_path) -> None:
    p = tmp_path / "r.csv"
    p.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_ratings(p)


def test_load_ok(tmp_path) -> None:
    p = tmp_path / "r.csv"
    p.write_text(HEADER + 'L1,navoiy,uz,kb_003,5,"a, b"\n', encoding="utf-8")
    assert load_ratings(p)[0].comment == "a, b"
