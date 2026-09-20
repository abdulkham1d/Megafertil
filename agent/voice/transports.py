"""Transports: the local microphone/speakers (Pipecat's PyAudio transport) and a WAV
transport that plays scripted caller audio and captures what the agent says.

The WAV transport is the test bench and the automated-session driver. The caller side
is a script of lines; each line is a WAV file that starts playing on a trigger:

    after: start        `delay_s` after the transport is ready (first line)
    after: bot_stopped  `delay_s` after the agent finished its turn (a normal reply)
    after: bot_started  `delay_s` after the agent started its turn (a barge-in)

Turn boundaries come from the dialogue processor (AgentTurnStarted/EndedFrame), not from
Pipecat's per-sentence bot-speaking frames.

Between lines the transport streams silence, like a live microphone would, so the VAD
and the turn timers behave exactly as with real audio. Output audio is written at the
speed of a sound card (`speed` > 1 runs the whole session faster for tests).
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from pathlib import Path

import yaml
from loguru import logger
from pipecat.frames.frames import (
    EndFrame,
    Frame,
    InputAudioRawFrame,
    OutputAudioRawFrame,
    StartFrame,
    UserStartedSpeakingFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.transports.base_input import BaseInputTransport
from pipecat.transports.base_output import BaseOutputTransport
from pipecat.transports.base_transport import BaseTransport, TransportParams

from agent.voice.audio import chunk_bytes, duration_s, load_mono16k, rms, write_wav
from agent.voice.config import IN_SAMPLE_RATE
from agent.voice.frames import AgentTurnEndedFrame, AgentTurnStartedFrame

TRIGGERS = ("start", "bot_stopped", "bot_started")


@dataclass(frozen=True)
class CallerLine:
    wav: Path
    after: str = "bot_stopped"
    delay_s: float = 0.5
    label: str = ""

    def __post_init__(self):
        if self.after not in TRIGGERS:
            raise ValueError(f"unknown trigger {self.after!r}; use one of {TRIGGERS}")


@dataclass(frozen=True)
class CallerScript:
    lines: tuple[CallerLine, ...]
    # keep streaming silence this long after the last line so the agent can finish
    tail_s: float = 20.0

    @classmethod
    def load(cls, path: Path) -> CallerScript:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        base = path.parent
        lines = tuple(
            CallerLine(
                wav=base / item["wav"],
                after=item.get("after", "bot_stopped"),
                delay_s=float(item.get("delay_s", 0.5)),
                label=item.get("label", item["wav"]),
            )
            for item in data["lines"]
        )
        return cls(lines, tail_s=float(data.get("tail_s", 20.0)))


class WavTransportParams(TransportParams):
    script: CallerScript | None = None
    speed: float = 1.0  # > 1: the session runs faster than real time (tests)
    chunk_ms: int = 20
    output_path: Path | None = None  # what the agent said, mono WAV at audio_out_sample_rate


@dataclass
class PlaybackEvent:
    label: str
    started_at: float  # seconds since transport start (monotonic-based)
    onset_monotonic: float | None = None  # first chunk with speech energy, time.monotonic()


class WavInputTransport(BaseInputTransport):
    """Streams the scripted caller lines (silence in between) as InputAudioRawFrames."""

    _params: WavTransportParams

    def __init__(self, params: WavTransportParams, **kwargs):
        super().__init__(params, **kwargs)
        self._bot_started = asyncio.Event()  # an agent turn started playing
        self._bot_stopped = asyncio.Event()  # an agent turn finished (set after the greeting)
        self._player_task: asyncio.Task | None = None
        self._t0 = 0.0
        self.events: list[PlaybackEvent] = []
        self.finished = asyncio.Event()

    @property
    def elapsed(self) -> float:
        return time.monotonic() - self._t0

    async def start(self, frame: StartFrame):
        await super().start(frame)
        self._t0 = time.monotonic()
        await self.set_transport_ready(frame)
        self._player_task = self.create_task(self._player())

    async def stop(self, frame: EndFrame):
        await self._stop_player()
        await super().stop(frame)

    async def cancel(self, frame):
        await self._stop_player()
        await super().cancel(frame)

    async def _stop_player(self):
        if self._player_task is not None:
            await self.cancel_task(self._player_task)
            self._player_task = None

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, AgentTurnStartedFrame):
            self._bot_stopped.clear()
            self._bot_started.set()
        elif isinstance(frame, AgentTurnEndedFrame):
            self._bot_started.clear()
            self._bot_stopped.set()
        elif isinstance(frame, UserStartedSpeakingFrame):
            self._bot_started.clear()  # a "bot_started" line must not fire on a stale turn

    async def _wait_for(self, line: CallerLine) -> None:
        if line.after == "bot_stopped":
            await self._bot_stopped.wait()
        elif line.after == "bot_started":
            await self._bot_started.wait()
        await self._sleep(line.delay_s)

    async def _sleep(self, seconds: float) -> None:
        await asyncio.sleep(seconds / self._params.speed)

    async def _player(self) -> None:
        rate = self.sample_rate
        size = chunk_bytes(self._params.chunk_ms, rate)
        chunk_s = self._params.chunk_ms / 1000
        script = self._params.script or CallerScript(())
        next_tick = time.monotonic()

        async def stream(pcm: bytes, event: PlaybackEvent | None = None) -> None:
            nonlocal next_tick
            for i in range(0, len(pcm), size):
                chunk = pcm[i : i + size].ljust(size, b"\x00")
                if event is not None and event.onset_monotonic is None and rms(chunk) > 0.01:
                    event.onset_monotonic = time.monotonic()
                await self.push_audio_frame(
                    InputAudioRawFrame(audio=chunk, sample_rate=rate, num_channels=1)
                )
                next_tick += chunk_s / self._params.speed
                behind = next_tick - time.monotonic()
                if behind >= WavOutputTransport.MIN_SLEEP_S:  # see the output transport
                    await asyncio.sleep(behind)
                else:
                    await asyncio.sleep(0)

        async def stream_silence(seconds: float) -> None:
            nonlocal next_tick
            end = time.monotonic() + seconds / self._params.speed
            while time.monotonic() < end:
                await stream(b"\x00" * size)

        for line in script.lines:
            # silence while waiting for the trigger, chunk by chunk, so the VAD keeps
            # receiving audio like a live microphone
            waiter = self.create_task(self._wait_for(line))
            while not waiter.done():
                await stream(b"\x00" * size)
            next_tick = time.monotonic()
            event = PlaybackEvent(line.label or line.wav.name, self.elapsed)
            self.events.append(event)
            logger.info(f"caller: playing {event.label} at {self.elapsed:.2f}s")
            await stream(load_mono16k(line.wav, rate), event)
            # the next "bot_stopped" line waits for the agent's reply to THIS line, even
            # when this line interrupted a turn (which ends the turn immediately)
            self._bot_stopped.clear()
        await stream_silence(script.tail_s)
        self.finished.set()


class WavOutputTransport(BaseOutputTransport):
    """Collects the agent's audio (paced like a sound card) and writes it to a WAV."""

    _params: WavTransportParams

    MIN_SLEEP_S = 0.03  # asyncio timers under the Windows clock resolution fire at once

    def __init__(self, params: WavTransportParams, **kwargs):
        super().__init__(params, **kwargs)
        self.audio = bytearray()
        self.writes: list[tuple[float, int]] = []  # (monotonic time, bytes)
        self._t0 = 0.0
        self._play_until = 0.0  # playback clock: when the audio written so far ends

    async def start(self, frame: StartFrame):
        await super().start(frame)
        self._t0 = time.monotonic()
        await self.set_transport_ready(frame)

    async def write_audio_frame(self, frame: OutputAudioRawFrame) -> bool:
        """Behave like a sound card: the write returns when there is room, i.e. the
        audio is consumed at real time (divided by `speed`)."""
        self.audio.extend(frame.audio)
        self.writes.append((time.monotonic(), len(frame.audio)))
        now = time.monotonic()
        self._play_until = max(now, self._play_until) + (
            duration_s(frame.audio, self.sample_rate) / self._params.speed
        )
        backlog = self._play_until - now
        if backlog >= self.MIN_SLEEP_S:
            await asyncio.sleep(backlog)
        return True

    async def stop(self, frame: EndFrame):
        await super().stop(frame)
        self.flush()

    def flush(self) -> None:
        if self._params.output_path is not None:
            write_wav(self._params.output_path, bytes(self.audio), self.sample_rate)

    @property
    def last_write_at(self) -> float | None:
        return self.writes[-1][0] if self.writes else None


class WavFileTransport(BaseTransport):
    def __init__(self, params: WavTransportParams):
        super().__init__()
        self._params = params
        self._input: WavInputTransport | None = None
        self._output: WavOutputTransport | None = None

    def input(self) -> FrameProcessor:
        if self._input is None:
            self._input = WavInputTransport(self._params, name="WavInput")
        return self._input

    def output(self) -> FrameProcessor:
        if self._output is None:
            self._output = WavOutputTransport(self._params, name="WavOutput")
        return self._output


def wav_transport(
    script: CallerScript | None,
    *,
    out_sample_rate: int,
    output_path: Path | None = None,
    speed: float = 1.0,
) -> WavFileTransport:
    return WavFileTransport(
        WavTransportParams(
            audio_in_enabled=True,
            audio_in_sample_rate=IN_SAMPLE_RATE,
            audio_out_enabled=True,
            audio_out_sample_rate=out_sample_rate,
            audio_out_10ms_chunks=2,  # 20 ms in flight: barge-in cuts within one chunk
            audio_out_end_silence_secs=0,
            script=script,
            speed=speed,
            output_path=output_path,
        )
    )


def local_transport(
    *, out_sample_rate: int, input_device: int | None = None, output_device: int | None = None
) -> BaseTransport:
    from pipecat.transports.local.audio import LocalAudioTransport, LocalAudioTransportParams

    return LocalAudioTransport(
        LocalAudioTransportParams(
            audio_in_enabled=True,
            audio_in_sample_rate=IN_SAMPLE_RATE,
            audio_out_enabled=True,
            audio_out_sample_rate=out_sample_rate,
            audio_out_10ms_chunks=2,
            audio_out_end_silence_secs=0,
            input_device_index=input_device,
            output_device_index=output_device,
        )
    )


def make_transport(kind: str, **kwargs) -> BaseTransport:
    """`local` (mic + speakers) or `wav` (scripted file transport); the pipeline is
    identical either side of it."""
    if kind == "local":
        return local_transport(**kwargs)
    if kind == "wav":
        return wav_transport(**kwargs)
    raise ValueError(f"unknown transport {kind!r}; use local or wav")


__all__ = [
    "CallerLine",
    "CallerScript",
    "WavFileTransport",
    "WavInputTransport",
    "WavOutputTransport",
    "WavTransportParams",
    "local_transport",
    "make_transport",
    "wav_transport",
]
