"""Silero VAD (MIT, ONNX bundled with Pipecat): the pipeline analyzer and a standalone
segmenter used by the tests and by `python -m agent.voice segment <wav>`."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams, VADState

from agent.voice.audio import load_mono16k, silence
from agent.voice.config import IN_SAMPLE_RATE, VADConfig

PAD_S = 0.6  # silence added around a bare file before segmenting


def make_vad_analyzer(config: VADConfig | None = None, sample_rate: int = IN_SAMPLE_RATE):
    config = config or VADConfig()
    return SileroVADAnalyzer(
        sample_rate=sample_rate,
        params=VADParams(
            confidence=config.confidence,
            start_secs=config.start_secs,
            stop_secs=config.stop_secs,
            min_volume=config.min_volume,
        ),
    )


@dataclass(frozen=True)
class Segment:
    start_s: float
    end_s: float

    @property
    def duration_s(self) -> float:
        return self.end_s - self.start_s


async def segment_pcm(
    pcm: bytes, config: VADConfig | None = None, sample_rate: int = IN_SAMPLE_RATE
) -> list[Segment]:
    """Speech segments of mono pcm16, as the pipeline's VAD would see them. `start_s`
    is when speech was first detected (i.e. `start_secs` after the true onset) and
    `end_s` when the VAD reported the stop (`stop_secs` after the true end)."""
    config = config or VADConfig()
    analyzer = make_vad_analyzer(config, sample_rate)
    analyzer.set_sample_rate(sample_rate)  # what the VADController does at pipeline setup
    frame_bytes = analyzer.num_frames_required() * 2
    # A live microphone streams silence before and after speech; the loudness gate
    # needs that warm-up, so a bare file gets the same padding (times are corrected).
    lead = silence(PAD_S, sample_rate)
    pcm = lead + pcm + silence(config.stop_secs + PAD_S, sample_rate)
    segments: list[Segment] = []
    start: float | None = None
    for offset in range(0, len(pcm) - frame_bytes + 1, frame_bytes):
        t = (offset + frame_bytes) / (2 * sample_rate) - PAD_S
        new_state = await analyzer.analyze_audio(pcm[offset : offset + frame_bytes])
        if new_state == VADState.SPEAKING and start is None:
            start = t  # STARTING -> SPEAKING (a STOPPING -> SPEAKING bounce is the same segment)
        elif new_state == VADState.QUIET and start is not None:
            segments.append(Segment(start, t))
            start = None
    if start is not None:
        segments.append(Segment(start, len(pcm) / (2 * sample_rate) - PAD_S))
    return segments


def segment_wav(path: Path, config: VADConfig | None = None) -> list[Segment]:
    return asyncio.run(segment_pcm(load_mono16k(path), config))
