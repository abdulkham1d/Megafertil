from __future__ import annotations

import numpy as np
import pytest

import bench.config as config
from bench.audio import Audio, save_wav
from bench.candidates import get_stt
from bench.datasets import Phrase
from bench.stt.run import parse_args, run_candidate, select_candidates


class EchoBackend:
    """Returns the reference (perfect), or a fixed wrong string, per phrase id."""

    name = "fake"

    def __init__(self, answers: dict[str, str]):
        self.answers = answers
        self.calls = 0

    def transcribe(self, audio: Audio, lang: str) -> str:
        self.calls += 1
        return self.answers["current"]


@pytest.fixture
def audio_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "AUDIO_DIR", tmp_path)
    rate = 16_000
    noise = (0.01 * np.random.default_rng(0).standard_normal(rate)).astype(np.float32)
    for condition in ("clean", "phone"):
        save_wav(tmp_path / condition / "ru_01.wav", noise, rate)
    save_wav(tmp_path / "clean" / "uz_01.wav", noise, rate)
    return tmp_path


def test_run_candidate_scores_and_skips_missing(audio_dir) -> None:
    phrases = [
        Phrase(id="ru_01", lang="ru", text="сколько капсул в упаковке"),
        Phrase(id="uz_01", lang="uz", text="salom dunyo", mixed=True),
        Phrase(id="uz_02", lang="uz", text="yo'q"),
    ]
    backend = EchoBackend({"current": "сколько капсул в упаковке"})
    results, missing = run_candidate(
        get_stt("rubaistt_v2_medium"), backend, phrases, ("clean", "phone"), warmup=True
    )
    assert missing == ["clean/uz_02", "phone/uz_01", "phone/uz_02"]
    assert [(r.condition, r.phrase_id) for r in results] == [
        ("clean", "ru_01"),
        ("clean", "uz_01"),
        ("phone", "ru_01"),
    ]
    ru = [r for r in results if r.phrase_id == "ru_01"]
    assert all(r.wer == 0.0 for r in ru)
    uz = next(r for r in results if r.phrase_id == "uz_01")
    assert uz.wer >= 1.0 and uz.mixed is True  # WER is unbounded above: 2 subs + 2 ins over 2 words
    assert all(r.latency_ms >= 0 and r.audio_s == pytest.approx(1.0) for r in results)
    # warm-up adds exactly one extra call
    assert backend.calls == len(results) + 1


def test_no_warmup(audio_dir) -> None:
    phrases = [Phrase(id="ru_01", lang="ru", text="a")]
    backend = EchoBackend({"current": "a"})
    results, _ = run_candidate(
        get_stt("rubaistt_v2_medium"), backend, phrases, ("clean",), warmup=False
    )
    assert backend.calls == len(results) == 1


def test_parse_args_defaults() -> None:
    args = parse_args([])
    assert args.candidate == ["all"] and args.condition == ["clean", "phone"]
    assert args.backend is None and not args.allow_unverified


def test_select_candidates() -> None:
    assert len(select_candidates(["all"])) == 3
    assert [c.id for c in select_candidates(["whisper_large_v3_turbo"])] == [
        "whisper_large_v3_turbo"
    ]
