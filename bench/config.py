"""Filesystem layout for the benchmark. Everything is relative to the repo root so the
harness runs identically on the laptop, the GPU box and inside Docker."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

Lang = Literal["uz", "ru"]
Condition = Literal["clean", "phone"]

LANGS: tuple[Lang, ...] = ("uz", "ru")
CONDITIONS: tuple[Condition, ...] = ("clean", "phone")

REPO_ROOT = Path(__file__).resolve().parent.parent
BENCH_DIR = REPO_ROOT / "bench"
DATA_DIR = BENCH_DIR / "data"
AUDIO_DIR = BENCH_DIR / "audio"
RESULTS_DIR = BENCH_DIR / "results"
STT_RESULTS_DIR = RESULTS_DIR / "stt"
TTS_RESULTS_DIR = RESULTS_DIR / "tts"
REPORT_PATH = BENCH_DIR / "REPORT.md"
LICENSES_PATH = BENCH_DIR / "LICENSES.md"
PHRASES_PATH = DATA_DIR / "phrases.yaml"
TTS_ANSWERS_PATH = DATA_DIR / "tts_answers.yaml"
RATINGS_PATH = RESULTS_DIR / "tts_ratings.csv"

# Downloaded weights live outside the repo tree by default; override on the GPU box.
MODELS_DIR = Path(os.environ.get("BENCH_MODELS_DIR", REPO_ROOT / "models"))

TARGET_SAMPLE_RATE = 16_000


def audio_path(condition: Condition, phrase_id: str) -> Path:
    return AUDIO_DIR / condition / f"{phrase_id}.wav"
