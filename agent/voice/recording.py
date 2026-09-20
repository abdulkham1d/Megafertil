"""Session recording (CLAUDE.md rule 9): a two-channel WAV from the first to the last
frame — caller on the left, agent on the right — built by Pipecat's AudioBufferProcessor
(which time-aligns both tracks with silence) and written when the pipeline ends. The
file is then uploaded through the CRM's finish endpoint by the voice session."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from loguru import logger
from pipecat.processors.audio.audio_buffer_processor import AudioBufferProcessor

from agent.voice.audio import duration_s, write_wav


@dataclass
class RecordingResult:
    path: Path
    sample_rate: int
    channels: int
    duration_s: float


class SessionRecorder:
    """Owns the AudioBufferProcessor and the output file."""

    def __init__(self, directory: Path, sample_rate: int = 16000, stem: str | None = None):
        self.directory = directory
        self.sample_rate = sample_rate
        self.stem = stem or datetime.now().strftime("session-%Y%m%d-%H%M%S")
        self.result: RecordingResult | None = None
        self.processor = AudioBufferProcessor(
            sample_rate=sample_rate, num_channels=2, auto_start_recording=True, name="Recorder"
        )

        @self.processor.event_handler("on_audio_data")
        async def on_audio_data(_processor, audio: bytes, rate: int, channels: int):
            self._write(audio, rate, channels)

    @property
    def path(self) -> Path:
        return self.directory / f"{self.stem}.wav"

    def _write(self, audio: bytes, rate: int, channels: int) -> None:
        if not audio:
            return
        write_wav(self.path, audio, rate, channels)
        self.result = RecordingResult(self.path, rate, channels, duration_s(audio, rate, channels))
        logger.info(f"recording written: {self.path} ({self.result.duration_s:.1f}s, {channels}ch)")

    async def stop(self) -> RecordingResult | None:
        await self.processor.stop_recording()
        return self.result
