"""Per-stage latency instrumentation (CLAUDE.md section 3: instrument every stage).

Caller turn:  vad_end_ms   last speech audio -> VAD stop (~ VAD stop_secs)
              stt_final_ms VAD stop -> final transcript
Agent turn:   rules_retrieval_ms  controller time minus LLM time (extraction, rules, KB)
              llm_first_token_ms  first LLM call of the turn (non-streaming backends: the
                                  whole response; Phase 2b measures a true first token)
              tts_first_chunk_ms  sentence pushed to TTS -> first audio chunk out of TTS
              interrupted_after_ms set when the caller barged in, from bot speech start

Everything is wall-clock (`time.perf_counter`) in milliseconds, stored on the CRM Turn
(`stages_json`) next to the controller's own `latency_ms`.
"""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field

from agent.kb import KBHit, KBSearch
from agent.llm import ChatBackend

STAGE_KEYS = (
    "vad_end_ms",
    "stt_final_ms",
    "rules_retrieval_ms",
    "llm_first_token_ms",
    "tts_first_chunk_ms",
    "interrupted_after_ms",
)


def now() -> float:
    return time.perf_counter()


def ms(seconds: float) -> int:
    return max(0, round(seconds * 1000))


# ------------------------------------------------------------------ caller side
@dataclass
class CallerTiming:
    """Timestamps collected while the caller speaks; consumed by the transcript."""

    last_speech: float | None = None  # last input frame with speech energy
    vad_stop: float | None = None  # VADUserStoppedSpeakingFrame
    turn_stop: float | None = None  # UserStoppedSpeakingFrame (end-of-turn decision)
    stt_final: float | None = None  # TranscriptionFrame

    def stages(self) -> dict[str, int]:
        out: dict[str, int] = {}
        if self.last_speech is not None and self.vad_stop is not None:
            out["vad_end_ms"] = ms(self.vad_stop - self.last_speech)
        if self.vad_stop is not None and self.stt_final is not None:
            out["stt_final_ms"] = ms(self.stt_final - self.vad_stop)
        return out

    def total_ms(self) -> int | None:
        if self.last_speech is not None and self.stt_final is not None:
            return ms(self.stt_final - self.last_speech)
        return None


# ------------------------------------------------------------------ agent side
class TimedLLM:
    """ChatBackend proxy that records the duration of every generate() call."""

    def __init__(self, inner: ChatBackend):
        self.inner = inner
        self.name = getattr(inner, "name", "llm")
        self.calls: list[float] = []

    def reset(self) -> None:
        self.calls = []

    def generate(self, **kwargs) -> str:
        started = now()
        try:
            return self.inner.generate(**kwargs)
        finally:
            self.calls.append(now() - started)

    @property
    def first_ms(self) -> int | None:
        return ms(self.calls[0]) if self.calls else None

    @property
    def total_s(self) -> float:
        return sum(self.calls)


class TimedKB:
    """KBSearch proxy that accumulates retrieval time."""

    def __init__(self, inner: KBSearch):
        self.inner = inner
        self.spent_s = 0.0

    def reset(self) -> None:
        self.spent_s = 0.0

    def _timed(self, fn, *args, **kwargs):
        started = now()
        try:
            return fn(*args, **kwargs)
        finally:
            self.spent_s += now() - started

    def search(self, query: str, lang: str, top_k: int = 3) -> list[KBHit]:
        return self._timed(self.inner.search, query, lang, top_k)

    def get(self, number: int, lang: str) -> KBHit | None:
        return self._timed(self.inner.get, number, lang)

    def has_language(self, lang: str) -> bool:
        return self.inner.has_language(lang)


@dataclass
class AgentTiming:
    handle_s: float = 0.0
    llm_first_ms: int | None = None
    llm_total_s: float = 0.0
    kb_s: float = 0.0

    def stages(self) -> dict[str, int]:
        out = {"rules_retrieval_ms": ms(max(0.0, self.handle_s - self.llm_total_s))}
        if self.llm_first_ms is not None:
            out["llm_first_token_ms"] = self.llm_first_ms
        return out


# ------------------------------------------------------------------ speech ledger
@dataclass
class Sentence:
    """One TTS sentence of an agent turn, from push to the end of its playback."""

    turn_idx: int
    index: int  # position within the turn
    text: str
    pushed: float
    group: int = 0  # every controller reply pushes one group of sentences
    started: float | None = None  # TTSStartedFrame seen after the TTS service
    first_audio: float | None = None
    stopped: float | None = None
    audio_bytes: int = 0
    sample_rate: int = 16000
    interrupted: bool = False

    @property
    def first_chunk_ms(self) -> int | None:
        return ms(self.first_audio - self.pushed) if self.first_audio is not None else None

    @property
    def audio_s(self) -> float:
        return self.audio_bytes / (2 * self.sample_rate) if self.sample_rate else 0.0


@dataclass
class SpeechLedger:
    """Shared between the DialogueProcessor (which pushes sentences) and the tracker
    after the TTS (which sees them start, produce audio, stop or get interrupted).

    The TTS speaks in FIFO order and an interruption drops everything queued, so a
    deque of pending sentences correlates TTS frames with sentences. Playback lags the
    TTS (the transport buffers audio), so the sentence a barge-in actually cut is found
    by walking the current run of sentences by audio duration from the moment the bot
    started speaking."""

    pending: deque[Sentence] = field(default_factory=deque)
    current: Sentence | None = None
    spoken: list[Sentence] = field(default_factory=list)
    interrupted: list[Sentence] = field(default_factory=list)
    dropped: int = 0
    group: int = 0
    # playback of the current group: when the transport started playing it
    group_started: float | None = None

    def new_group(self) -> int:
        self.group += 1
        return self.group

    @property
    def bot_speaking_since(self) -> float | None:
        return self.group_started

    def push(self, turn_idx: int, index: int, text: str) -> Sentence:
        sentence = Sentence(turn_idx, index, text, pushed=now(), group=self.group)
        self.pending.append(sentence)
        return sentence

    def on_tts_started(self) -> None:
        if self.pending:
            self.current = self.pending.popleft()
            self.current.started = now()

    def on_tts_audio(self, nbytes: int, sample_rate: int) -> Sentence | None:
        """Returns the sentence when this is its first audio chunk."""
        current = self.current
        if current is None:
            return None
        current.audio_bytes += nbytes
        current.sample_rate = sample_rate
        if current.first_audio is None:
            current.first_audio = now()
            return current
        return None

    def on_tts_stopped(self) -> None:
        if self.current is not None:
            self.current.stopped = now()
            self.spoken.append(self.current)
            self.current = None

    def on_bot_started(self) -> None:
        """Per-sentence from the transport; the first one of a group marks its start."""
        if self.group_started is None:
            self.group_started = now()

    def on_bot_stopped(self) -> None:
        pass  # per-sentence; the group end is decided by the dialogue processor

    def on_group_ended(self) -> None:
        self.group_started = None

    def group_sentences(self, group: int) -> list[Sentence]:
        done = [s for s in self.spoken if s.group == group]
        if self.current is not None and self.current.group == group:
            done.append(self.current)
        return done

    def on_interruption(self) -> tuple[Sentence | None, int | None]:
        """The sentence being played when the caller barged in (marked interrupted) and
        how long the bot had been speaking, in ms. Drops everything still queued."""
        elapsed = ms(now() - self.group_started) if self.group_started else None
        candidates = self.group_sentences(self.group)
        hit: Sentence | None = None
        if elapsed is not None and candidates:
            played = 0.0
            for sentence in candidates:
                played += sentence.audio_s
                if elapsed / 1000 < played:
                    hit = sentence
                    break
            hit = hit or candidates[-1]
        elif self.current is not None:
            hit = self.current
        if hit is not None:
            hit.interrupted = True
            self.interrupted.append(hit)
        if self.current is not None:
            self.current.stopped = now()
            self.current = None
        self.dropped += len(self.pending)
        self.pending.clear()
        self.group_started = None
        return hit, elapsed

    @property
    def busy(self) -> bool:
        return self.current is not None or bool(self.pending)
