"""Small audio helpers shared by the voice pipeline and its tests: WAV I/O (16-bit
PCM), resampling, silence/tone generation, RMS and sentence splitting for TTS."""

from __future__ import annotations

import math
import re
import struct
import wave
from array import array
from pathlib import Path

import numpy as np

SAMPLE_WIDTH = 2  # 16-bit PCM everywhere


def read_wav(path: Path) -> tuple[bytes, int, int]:
    """-> (pcm16 bytes, sample_rate, channels)."""
    with wave.open(str(path), "rb") as wf:
        if wf.getsampwidth() != SAMPLE_WIDTH:
            raise ValueError(f"{path}: expected 16-bit PCM, got {wf.getsampwidth() * 8}-bit")
        return wf.readframes(wf.getnframes()), wf.getframerate(), wf.getnchannels()


def write_wav(path: Path, pcm: bytes, sample_rate: int, channels: int = 1) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(SAMPLE_WIDTH)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm)


def to_mono(pcm: bytes, channels: int) -> bytes:
    if channels == 1:
        return pcm
    samples = np.frombuffer(pcm, dtype=np.int16).reshape(-1, channels)
    return samples.mean(axis=1).astype(np.int16).tobytes()


def resample(pcm: bytes, src_rate: int, dst_rate: int) -> bytes:
    """Linear-interpolation resampling of mono pcm16 (good enough for plumbing)."""
    if src_rate == dst_rate or not pcm:
        return pcm
    samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
    n_out = round(len(samples) * dst_rate / src_rate)
    src_x = np.linspace(0.0, 1.0, num=len(samples), endpoint=False)
    dst_x = np.linspace(0.0, 1.0, num=n_out, endpoint=False)
    out = np.interp(dst_x, src_x, samples)
    return np.clip(out, -32768, 32767).astype(np.int16).tobytes()


def load_mono16k(path: Path, sample_rate: int = 16000) -> bytes:
    pcm, rate, channels = read_wav(path)
    return resample(to_mono(pcm, channels), rate, sample_rate)


def silence(seconds: float, sample_rate: int) -> bytes:
    return b"\x00" * (int(seconds * sample_rate) * SAMPLE_WIDTH)


def tone(seconds: float, sample_rate: int, freq: float = 440.0, amplitude: float = 0.3) -> bytes:
    """A sine tone — the fake TTS's "speech" in tests (deterministic, clearly audible)."""
    n = int(seconds * sample_rate)
    samples = array(
        "h",
        (int(amplitude * 32767 * math.sin(2 * math.pi * freq * i / sample_rate)) for i in range(n)),
    )
    return samples.tobytes()


def rms(pcm: bytes) -> float:
    """Root-mean-square in [0, 1] of pcm16."""
    if len(pcm) < SAMPLE_WIDTH:
        return 0.0
    samples = np.frombuffer(pcm[: len(pcm) - len(pcm) % SAMPLE_WIDTH], dtype=np.int16)
    return float(np.sqrt(np.mean(samples.astype(np.float64) ** 2)) / 32768.0)


def split_stereo(pcm: bytes) -> tuple[bytes, bytes]:
    """Interleaved stereo pcm16 -> (left, right)."""
    samples = np.frombuffer(pcm, dtype=np.int16).reshape(-1, 2)
    return samples[:, 0].tobytes(), samples[:, 1].tobytes()


def duration_s(pcm: bytes, sample_rate: int, channels: int = 1) -> float:
    return len(pcm) / (SAMPLE_WIDTH * channels * sample_rate)


def chunk_bytes(chunk_ms: int, sample_rate: int, channels: int = 1) -> int:
    return int(sample_rate * chunk_ms / 1000) * SAMPLE_WIDTH * channels


def pack_pcm(samples: list[int]) -> bytes:
    return struct.pack(f"<{len(samples)}h", *samples)


_SENTENCE_END = re.compile(r"(?<=[.!?…])\s+(?=[«\"'(A-ZА-ЯЁ0-9])")


def split_sentences(text: str) -> list[str]:
    """Split an agent turn into sentences for sentence-by-sentence TTS. Decimal points
    ("АМГ < 0.2") and abbreviations without a following capital stay intact."""
    parts = [p.strip() for p in _SENTENCE_END.split(text.strip()) if p.strip()]
    return parts or ([text.strip()] if text.strip() else [])
