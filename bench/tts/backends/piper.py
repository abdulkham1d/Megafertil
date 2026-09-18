"""Piper (rhasspy/piper, MIT; voices from rhasspy/piper-voices with per-voice licenses).

Expects MODELS_DIR/piper/<voice>.onnx and <voice>.onnx.json, downloaded with
`bench/scripts/download_models.sh`. Supports both the archived piper-tts 1.2 API
(`synthesize_stream_raw`) and the piper1-gpl >= 1.3 API (`synthesize` yielding
AudioChunk). Piper is CPU-first; `device` selects CUDA only if onnxruntime-gpu is present.
"""

from __future__ import annotations

from pathlib import Path

from bench.candidates import TTSCandidate
from bench.config import MODELS_DIR, Lang
from bench.tts.backends import Synthesis, collect_stream, int16_bytes_to_float


def voice_path(voice: str) -> Path:
    return MODELS_DIR / "piper" / f"{voice}.onnx"


class PiperTTS:
    name = "piper"

    def __init__(self, candidate: TTSCandidate, device: str = "cpu"):
        from piper import PiperVoice

        voice = str(candidate.params["voice"])
        onnx = voice_path(voice)
        if not onnx.exists():
            raise FileNotFoundError(f"{onnx} missing; run bench/scripts/download_models.sh piper")
        self._voice = PiperVoice.load(str(onnx), use_cuda=device.startswith("cuda"))
        self._sample_rate = int(self._voice.config.sample_rate)

    def _chunks(self, text: str):
        if hasattr(self._voice, "synthesize"):  # piper >= 1.3
            for chunk in self._voice.synthesize(text):
                yield int16_bytes_to_float(chunk.audio_int16_bytes)
        else:  # piper-tts 1.2
            for raw in self._voice.synthesize_stream_raw(text):
                yield int16_bytes_to_float(raw)

    def synthesize(self, text: str, lang: Lang) -> Synthesis:
        if lang != "ru":
            raise ValueError("only Russian Piper voices are registered")
        return collect_stream(self._chunks(text), self._sample_rate)
