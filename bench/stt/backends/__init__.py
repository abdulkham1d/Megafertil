"""STT backend adapters. Heavy imports (torch, transformers, faster-whisper) happen inside
`load_backend` so the rest of the harness and the unit tests stay import-light."""

from __future__ import annotations

from typing import Protocol

from bench.audio import Audio
from bench.candidates import STTBackend as STTBackendName
from bench.candidates import STTCandidate
from bench.config import Lang


class STTBackend(Protocol):
    name: str

    def transcribe(self, audio: Audio, lang: Lang) -> str: ...


def load_backend(
    name: STTBackendName,
    candidate: STTCandidate,
    device: str = "cuda",
    compute_type: str = "float16",
) -> STTBackend:
    if name not in candidate.backends:
        raise ValueError(f"{candidate.id} does not support backend {name!r}: {candidate.backends}")
    if name == "transformers":
        from bench.stt.backends.transformers_asr import TransformersASR

        return TransformersASR(candidate, device=device, compute_type=compute_type)
    if name == "faster_whisper":
        from bench.stt.backends.faster_whisper import FasterWhisperASR

        return FasterWhisperASR(candidate, device=device, compute_type=compute_type)
    raise ValueError(f"unknown STT backend {name!r}")
