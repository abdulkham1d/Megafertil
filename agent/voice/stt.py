"""STT services for the voice pipeline.

`LocalWhisperSTT`  faster-whisper on CPU (int8) with language identification per
                   utterance restricted to the languages the agent serves, plus optional
                   streaming partials while the caller is still speaking.
`ScriptedSTT`      test double: returns scripted transcripts per VAD segment, so the
                   pipeline can be exercised without a model download.

Both are Pipecat `SegmentedSTTService`s: audio is buffered between the VAD start and
stop frames and transcribed as one segment.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, Iterable

import numpy as np
from loguru import logger
from pipecat.frames.frames import (
    ErrorFrame,
    Frame,
    InterimTranscriptionFrame,
    TranscriptionFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.processors.frame_processor import FrameDirection
from pipecat.services.settings import STTSettings
from pipecat.services.stt_service import SegmentedSTTService
from pipecat.services.whisper.stt import WhisperSTTService, WhisperSTTSettings
from pipecat.transcriptions.language import Language
from pipecat.utils.time import time_now_iso8601

from agent.voice.config import STTConfig

LANGUAGE_ENUM = {"ru": Language.RU, "uz": Language.UZ}


def pcm_to_float(audio: bytes) -> np.ndarray:
    return np.frombuffer(audio, dtype=np.int16).astype(np.float32) / 32768.0


def pick_language(
    all_probs: Iterable[tuple[str, float]], allowed: tuple[str, ...], default: str
) -> tuple[str, float]:
    """Best language among `allowed` from faster-whisper's full distribution."""
    probs = {lang: prob for lang, prob in all_probs if lang in allowed}
    if not probs:
        return default, 0.0
    lang = max(probs, key=probs.get)
    return lang, float(probs[lang])


class LocalWhisperSTT(WhisperSTTService):
    """faster-whisper on CPU with per-utterance language ID (ru | uz)."""

    def __init__(self, config: STTConfig | None = None, **kwargs):
        self.config = config or STTConfig()
        self._partial_task: asyncio.Task | None = None
        self._partial_lock = asyncio.Lock()
        super().__init__(
            device=self.config.device,
            compute_type=self.config.compute_type,
            settings=WhisperSTTSettings(model=self.config.model, language=None),
            trailing_silence_secs=self.config.trailing_silence_secs,
            **kwargs,
        )

    def _load(self):
        from faster_whisper import WhisperModel

        self.config.download_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"Loading faster-whisper {self.config.model} ({self.config.compute_type}, CPU)")
        self._model = WhisperModel(
            self.config.model,
            device=self._device,
            compute_type=self._compute_type,
            download_root=str(self.config.download_dir),
        )

    # ------------------------------------------------------------ language ID + final
    def _transcribe_sync(self, audio: bytes, language: str | None) -> tuple[str, str, float]:
        """-> (text, language, language_probability); runs in a worker thread."""
        assert self._model is not None
        samples = pcm_to_float(audio)
        if language is None:
            _top, _p, all_probs = self._model.detect_language(samples)
            language, prob = pick_language(all_probs, self.config.languages, "ru")
        else:
            prob = 1.0
        segments, _info = self._model.transcribe(
            samples,
            language=language,
            beam_size=1,
            initial_prompt=self.config.domain_prompt or None,
        )
        text = " ".join(s.text.strip() for s in segments).strip()
        return text, language, prob

    async def run_stt(self, audio: bytes) -> AsyncGenerator[Frame, None]:
        if not self._model:
            yield ErrorFrame("Whisper model not available")
            return
        await self._cancel_partials()
        await self.start_processing_metrics()
        try:
            async with self._partial_lock:
                text, language, prob = await asyncio.to_thread(self._transcribe_sync, audio, None)
        except Exception as exc:
            yield ErrorFrame(error=f"whisper failed: {exc}")
            return
        finally:
            await self.stop_processing_metrics()
        if not text:
            logger.debug("empty transcription for a VAD segment")
            return
        logger.debug(f"Transcription [{language} {prob:.2f}]: {text}")
        yield TranscriptionFrame(
            text,
            self._user_id,
            time_now_iso8601(),
            LANGUAGE_ENUM.get(language),
            result={"language": language, "probability": prob},
            finalized=True,
        )

    # ------------------------------------------------------------ streaming partials
    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, VADUserStartedSpeakingFrame) and self.config.partial_interval_s > 0:
            await self._cancel_partials()
            self._partial_task = self.create_task(self._partials_loop())
        elif isinstance(frame, VADUserStoppedSpeakingFrame):
            await self._cancel_partials()

    async def _cancel_partials(self) -> None:
        if self._partial_task is not None:
            await self.cancel_task(self._partial_task)
            self._partial_task = None

    async def _partials_loop(self) -> None:
        """Every `partial_interval_s` transcribe the audio buffered so far and push an
        InterimTranscriptionFrame. The final always wins (it runs after VAD stop)."""
        interval = self.config.partial_interval_s
        while True:
            await asyncio.sleep(interval)
            audio = bytes(self._audio_buffer)
            if len(audio) < self._audio_buffer_size_1s:
                continue
            if self._partial_lock.locked():
                continue  # a transcription is running; skip this tick
            async with self._partial_lock:
                try:
                    text, language, prob = await asyncio.to_thread(
                        self._transcribe_sync, audio, None
                    )
                except Exception as exc:
                    logger.warning(f"partial transcription failed: {exc}")
                    continue
            if text:
                await self.push_frame(
                    InterimTranscriptionFrame(
                        text,
                        self._user_id,
                        time_now_iso8601(),
                        LANGUAGE_ENUM.get(language),
                        result={"language": language, "probability": prob, "partial": True},
                    )
                )


class ScriptedSTT(SegmentedSTTService):
    """Returns the next scripted line for every VAD segment (tests, no model). Lines are
    `(text, lang)` or plain text (ru); `None` skips a segment (no transcript)."""

    def __init__(self, lines: Iterable, **kwargs):
        super().__init__(
            sample_rate=16000, settings=STTSettings(model=None, language=None), **kwargs
        )
        self._lines = list(lines)
        self.segments: list[bytes] = []

    def can_generate_metrics(self) -> bool:
        return False

    def wants_wav_segments(self) -> bool:
        return False  # raw pcm16, so tests can measure segment durations

    async def run_stt(self, audio: bytes) -> AsyncGenerator[Frame, None]:
        self.segments.append(audio)
        if not self._lines:
            return
        line = self._lines.pop(0)
        if line is None:
            return
        text, lang = (line, "ru") if isinstance(line, str) else line
        yield TranscriptionFrame(
            text,
            self._user_id,
            time_now_iso8601(),
            LANGUAGE_ENUM.get(lang),
            result={"language": lang, "probability": 1.0},
            finalized=True,
        )
