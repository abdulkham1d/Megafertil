"""TTS services for the voice pipeline.

`make_piper_tts`  Pipecat's in-process Piper service (piper-tts 1.x, GPL-3.0 runtime —
                  docs/DECISIONS.md) with a CC0 Russian voice, voices cached under
                  models/piper. Piper synthesises sentence by sentence and streams the
                  audio chunks, which is what the pipeline pushes it: one sentence at a
                  time (agent/voice/dialogue.py), so barge-in cuts at sentence level.
`ToneTTS`         test double: a sine tone whose length grows with the text, streamed in
                  20 ms chunks with a configurable first-chunk delay.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, AsyncIterator

from pipecat.frames.frames import Frame
from pipecat.services.settings import TTSSettings
from pipecat.services.tts_service import TTSService

from agent.voice.audio import chunk_bytes, tone
from agent.voice.config import TTSConfig


def make_piper_tts(config: TTSConfig | None = None) -> TTSService:
    from pipecat.services.piper.tts import PiperTTSService

    config = config or TTSConfig()
    config.download_dir.mkdir(parents=True, exist_ok=True)
    return PiperTTSService(
        download_dir=config.download_dir,
        settings=PiperTTSService.Settings(voice=config.voice),
    )


class ToneTTS(TTSService):
    """Deterministic fake: `seconds_per_word` of a 440 Hz tone per word (min 0.3 s)."""

    def __init__(
        self,
        *,
        sample_rate: int = 16000,
        seconds_per_word: float = 0.25,
        first_chunk_delay_s: float = 0.0,
        realtime: bool = True,
        **kwargs,
    ):
        super().__init__(
            push_start_frame=True,
            push_stop_frames=True,
            sample_rate=sample_rate,
            settings=TTSSettings(model=None, voice=None, language=None),
            **kwargs,
        )
        self._rate = sample_rate
        self._seconds_per_word = seconds_per_word
        self._first_chunk_delay_s = first_chunk_delay_s
        self._realtime = realtime
        self.spoken: list[str] = []

    def can_generate_metrics(self) -> bool:
        return False

    def duration_for(self, text: str) -> float:
        return max(0.3, self._seconds_per_word * len(text.split()))

    async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame, None]:
        self.spoken.append(text)
        pcm = tone(self.duration_for(text), self._rate)
        size = chunk_bytes(20, self._rate)

        async def chunks() -> AsyncIterator[bytes]:
            if self._first_chunk_delay_s:
                await asyncio.sleep(self._first_chunk_delay_s)
            for i in range(0, len(pcm), size):
                yield pcm[i : i + size]
                await asyncio.sleep(0)

        async for frame in self._stream_audio_frames_from_iterator(
            chunks(), in_sample_rate=self._rate, context_id=context_id
        ):
            yield frame
