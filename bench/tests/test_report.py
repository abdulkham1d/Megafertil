from __future__ import annotations

import pytest

import bench.report as report
from bench.config import REPORT_PATH
from bench.results import STTResult, TTSResult
from bench.tts.ratings import RatingSummary


def _stt(**kw) -> STTResult:
    base = dict(
        candidate="c1",
        backend="transformers",
        phrase_id="ru_01",
        lang="ru",
        condition="clean",
        mixed=False,
        reference="один два три четыре",
        hypothesis="один два три пять",
        wer=0.25,
        cer=0.1,
        audio_s=2.0,
        latency_ms=400.0,
    )
    return STTResult(**{**base, **kw})


def test_splice_replaces_only_the_block() -> None:
    doc = "intro\n<!-- BEGIN GENERATED:stt -->\nold\n<!-- END GENERATED:stt -->\noutro\n"
    out = report.splice(doc, "stt", "new\n")
    assert out == "intro\n<!-- BEGIN GENERATED:stt -->\nnew\n<!-- END GENERATED:stt -->\noutro\n"
    assert report.splice(out, "stt", "again\n").count("again") == 1


def test_splice_missing_markers() -> None:
    with pytest.raises(ValueError):
        report.splice("nothing here", "stt", "x")


def test_report_template_has_all_markers() -> None:
    text = REPORT_PATH.read_text(encoding="utf-8")
    for name in report.SECTIONS:
        assert (
            f"<!-- BEGIN GENERATED:{name} -->" in text and f"<!-- END GENERATED:{name} -->" in text
        )


def test_stt_table_groups_and_mixed_rows() -> None:
    rows = [
        _stt(),
        _stt(phrase_id="ru_02", hypothesis="один два три четыре", wer=0.0),
        _stt(
            phrase_id="uz_09",
            lang="uz",
            mixed=True,
            reference="salom dunyo",
            hypothesis="salom",
            wer=0.5,
        ),
        _stt(phrase_id="ru_01", condition="phone", hypothesis="", wer=1.0),
    ]
    table = report.stt_table(rows)
    assert "| c1 | transformers | ru | clean | 2 | 12.5% |" in table
    assert "| c1 | transformers | uz | clean | 1 | 50.0% |" in table
    assert "| c1 | transformers | uz-mixed | clean | 1 | 50.0% |" in table
    assert "| c1 | transformers | ru | phone | 1 | 100.0% |" in table


def test_stt_worst_table_orders_by_wer() -> None:
    rows = [_stt(wer=0.1), _stt(phrase_id="ru_02", wer=0.9, hypothesis="")]
    table = report.stt_worst_table(rows, per_candidate=1)
    assert "clean/ru_02" in table and "clean/ru_01" not in table and "_(empty)_" in table


def test_tts_table_with_ratings_and_blocking_engine() -> None:
    rows = [
        TTSResult(
            candidate="navoiy",
            backend="navoiy",
            answer_id="kb_003",
            lang="uz",
            raw_text=False,
            text="t",
            wav_path="w",
            audio_s=3.0,
            ttfa_ms=180.0,
            total_ms=900.0,
        ),
        TTSResult(
            candidate="chatterbox_multilingual",
            backend="chatterbox",
            answer_id="kb_003",
            lang="ru",
            raw_text=True,
            text="t",
            wav_path="w",
            audio_s=3.0,
            ttfa_ms=None,
            total_ms=1500.0,
        ),
    ]
    ratings = [
        RatingSummary("navoiy", "uz", 4.2, 0.5, 30, 3),
        RatingSummary("chatterbox_multilingual", "ru", 3.0, 0.0, 10, 1),
    ]
    table = report.tts_table(rows, ratings)
    assert "| navoiy | uz | spoken form | 1 | 180 | 180 | 900 | 0.30 | 4.20 ± 0.50 |" in table
    assert "n/a (blocking)" in table and "(only 1 listener)" in table and "raw KB text" in table


def test_empty_tables_have_placeholder() -> None:
    assert "No results yet" in report.stt_table([])
    assert "No results yet" in report.tts_table([], [])


def test_render_with_no_results_keeps_recommendations(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(report, "STT_RESULTS_DIR", tmp_path / "stt")
    monkeypatch.setattr(report, "TTS_RESULTS_DIR", tmp_path / "tts")
    monkeypatch.setattr(report, "load_ratings", lambda: [])
    out = report.render()
    assert "### STT recommendation" in out and "### TTS recommendation" in out
    assert out.count("<!-- BEGIN GENERATED:stt -->") == 1


def test_fmt_nan() -> None:
    assert (
        report._fmt(float("nan")) == "—"
        and report._fmt(None) == "—"
        and report._fmt(12.34, 1, "%") == "12.3%"
    )
