from __future__ import annotations

import pytest

from bench.results import STTResult, TTSResult, read_all, read_jsonl, write_jsonl


def _stt(**kw) -> STTResult:
    base = dict(
        candidate="c",
        backend="b",
        phrase_id="ru_01",
        lang="ru",
        condition="clean",
        mixed=False,
        reference="r",
        hypothesis="h",
        wer=0.5,
        cer=0.2,
        audio_s=2.0,
        latency_ms=500.0,
    )
    return STTResult(**{**base, **kw})


def test_stt_round_trip(tmp_path) -> None:
    path = tmp_path / "c.jsonl"
    rows = [_stt(), _stt(phrase_id="ru_02", condition="phone")]
    write_jsonl(path, rows)
    assert read_jsonl(path, STTResult) == rows


def test_rtf() -> None:
    assert _stt().rtf == pytest.approx(0.25)


def test_read_missing_is_empty(tmp_path) -> None:
    assert read_jsonl(tmp_path / "nope.jsonl", STTResult) == []
    assert read_all(tmp_path, TTSResult) == []


def test_read_all_merges_files(tmp_path) -> None:
    write_jsonl(tmp_path / "a.jsonl", [_stt(candidate="a")])
    write_jsonl(tmp_path / "b.jsonl", [_stt(candidate="b")])
    assert [r.candidate for r in read_all(tmp_path, STTResult)] == ["a", "b"]


def test_tts_result_ttfa_optional() -> None:
    r = TTSResult(
        candidate="c",
        backend="b",
        answer_id="kb_003",
        lang="uz",
        raw_text=False,
        text="t",
        wav_path="x.wav",
        audio_s=4.0,
        ttfa_ms=None,
        total_ms=2000.0,
    )
    assert r.ttfa_ms is None and r.rtf == pytest.approx(0.5)
