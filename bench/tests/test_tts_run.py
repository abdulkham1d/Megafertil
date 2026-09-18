from __future__ import annotations

import numpy as np
import pytest

import bench.tts.run as run_mod
from bench.candidates import get_tts
from bench.datasets import TTSAnswer
from bench.results import TTSResult
from bench.tts.backends import Synthesis, collect_blocking, collect_stream
from bench.tts.run import parse_args, run_candidate, select_candidates


class FakeTTS:
    name = "fake"

    def __init__(self, streaming: bool):
        self.streaming = streaming
        self.calls: list[tuple[str, str]] = []

    def synthesize(self, text: str, lang: str) -> Synthesis:
        self.calls.append((text, lang))
        samples = np.zeros(2400, dtype=np.float32)
        return Synthesis(
            samples=samples,
            sample_rate=24_000,
            ttfa_ms=50.0 if self.streaming else None,
            total_ms=120.0,
        )


ANSWERS = [
    TTSAnswer(
        id="kb_001",
        kb_number=1,
        topic="t",
        ru="1 к",
        ru_spoken="одна капсула",
        uz_spoken="bitta kapsula",
    ),
    TTSAnswer(
        id="kb_002",
        kb_number=2,
        topic="t",
        ru="2 к",
        ru_spoken="две капсулы",
        uz_spoken="ikkita kapsula",
    ),
]


@pytest.fixture
def results_dir(tmp_path, monkeypatch):
    out = tmp_path / "bench" / "results" / "tts"
    monkeypatch.setattr(run_mod, "TTS_RESULTS_DIR", out)
    return out


def test_run_candidate_writes_wavs_and_skips_unsupported_lang(results_dir) -> None:
    backend = FakeTTS(streaming=True)
    results = run_candidate(get_tts("piper_ru_denis"), backend, ANSWERS, ("uz", "ru"), warmup=True)
    assert [r.answer_id for r in results] == ["kb_001", "kb_002"]
    assert all(r.lang == "ru" and r.ttfa_ms == 50.0 for r in results)
    assert backend.calls[0] == ("одна капсула", "ru")  # warm-up
    assert len(backend.calls) == 3
    for r in results:
        assert (results_dir / "piper_ru_denis" / "ru" / f"{r.answer_id}.wav").exists()
        assert r.audio_s == pytest.approx(0.1)
        assert isinstance(r, TTSResult)


def test_raw_text_uses_kb_verbatim(results_dir) -> None:
    backend = FakeTTS(streaming=False)
    results = run_candidate(
        get_tts("chatterbox_multilingual"), backend, ANSWERS, ("ru",), raw=True, warmup=False
    )
    assert [r.text for r in results] == ["1 к", "2 к"]
    assert all(r.raw_text and r.ttfa_ms is None for r in results)
    assert (results_dir / "chatterbox_multilingual" / "ru" / "kb_001.raw.wav").exists()


def test_collect_stream_measures_first_chunk() -> None:
    def chunks():
        yield np.ones(10, dtype=np.float32)
        yield np.ones(5, dtype=np.float32)

    s = collect_stream(chunks(), 16_000)
    assert len(s.samples) == 15 and s.ttfa_ms is not None and s.ttfa_ms <= s.total_ms


def test_collect_stream_empty() -> None:
    s = collect_stream(iter(()), 16_000)
    assert len(s.samples) == 0 and s.ttfa_ms is None


def test_collect_blocking() -> None:
    s = collect_blocking(lambda: np.zeros((1, 8)), lambda _w: 22_050)
    assert s.samples.shape == (8,) and s.sample_rate == 22_050 and s.ttfa_ms is None


def test_parse_args_and_select() -> None:
    args = parse_args(["--candidate", "navoiy", "--lang", "uz", "--raw"])
    assert args.candidate == ["navoiy"] and args.lang == ["uz"] and args.raw
    assert [c.id for c in select_candidates(["navoiy"])] == ["navoiy"]
    assert len(select_candidates(["all"])) == 6
