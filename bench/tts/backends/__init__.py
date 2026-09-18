"""TTS backend adapters. Each adapter owns its timing because streaming semantics differ:
a streaming engine reports time-to-first-audio (TTFA) from its first chunk, a
non-streaming engine reports ttfa_ms=None and only total_ms."""

from __future__ import annotations

import time
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Protocol

import numpy as np

from bench.candidates import TTSCandidate
from bench.config import Lang


@dataclass(frozen=True)
class Synthesis:
    samples: np.ndarray  # float32 mono
    sample_rate: int
    ttfa_ms: float | None
    total_ms: float

    @property
    def duration_s(self) -> float:
        return len(self.samples) / self.sample_rate


class TTSBackend(Protocol):
    name: str

    def synthesize(self, text: str, lang: Lang) -> Synthesis: ...


def collect_stream(
    chunks: Iterable[np.ndarray] | Iterator[np.ndarray], sample_rate: int
) -> Synthesis:
    """Consume a chunk iterator, timing the first chunk (TTFA) and the whole stream."""
    t0 = time.perf_counter()
    ttfa_ms: float | None = None
    parts: list[np.ndarray] = []
    for chunk in chunks:
        if ttfa_ms is None:
            ttfa_ms = (time.perf_counter() - t0) * 1000.0
        parts.append(np.asarray(chunk, dtype=np.float32).reshape(-1))
    total_ms = (time.perf_counter() - t0) * 1000.0
    samples = np.concatenate(parts) if parts else np.zeros(0, dtype=np.float32)
    return Synthesis(samples=samples, sample_rate=sample_rate, ttfa_ms=ttfa_ms, total_ms=total_ms)


def collect_blocking(produce, sample_rate_of) -> Synthesis:
    """Time a non-streaming call: `produce()` returns the waveform, `sample_rate_of(wav)`
    its sample rate."""
    t0 = time.perf_counter()
    wav = produce()
    total_ms = (time.perf_counter() - t0) * 1000.0
    samples = np.asarray(wav, dtype=np.float32).reshape(-1)
    return Synthesis(
        samples=samples, sample_rate=int(sample_rate_of(wav)), ttfa_ms=None, total_ms=total_ms
    )


def int16_bytes_to_float(raw: bytes) -> np.ndarray:
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def load_backend(candidate: TTSCandidate, device: str = "cuda") -> TTSBackend:
    if candidate.backend == "navoiy":
        from bench.tts.backends.navoiy import NavoiyTTS

        return NavoiyTTS(candidate)
    if candidate.backend == "qwen3_tts":
        from bench.tts.backends.qwen3_tts import Qwen3TTS

        return Qwen3TTS(candidate, device=device)
    if candidate.backend == "chatterbox":
        from bench.tts.backends.chatterbox import ChatterboxTTS

        return ChatterboxTTS(candidate, device=device)
    if candidate.backend == "piper":
        from bench.tts.backends.piper import PiperTTS

        return PiperTTS(candidate, device=device)
    raise ValueError(f"unknown TTS backend {candidate.backend!r}")
