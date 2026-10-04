"""Pipecat glue around the Phase 1 dialogue controller (which stays unchanged).

DialogueProcessor  (before the TTS)  final transcripts -> controller.handle() in a worker
                   thread -> one TTSSpeakFrame per sentence; language policy; caller /
                   agent stage timings; agent-turn boundaries; ends the pipeline when
                   the session closes.
SpeechTracker      (after the TTS)   correlates TTS frames and bot speech with the
                   sentences pushed, so first-chunk latency and barge-in are attributed
                   to the right sentence.
VoiceTurnSink      wraps the CRM / memory sink: turns are streamed live with their stage
                   latencies; agent turns wait for their first audio chunk; the finish
                   (with the recording) happens after the pipeline ends.

Playback lags synthesis: Piper produces a whole turn in well under its playing time, so
"the agent is still speaking" is tracked on the output side — Pipecat emits one
BotStarted/BotStoppedSpeaking pair per sentence as it is played — and a speech group
(everything one controller reply pushed) ends when every sentence that produced audio
has been played, or when the caller barges in.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from loguru import logger
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    CancelFrame,
    EndFrame,
    EndTaskFrame,
    ErrorFrame,
    Frame,
    InputAudioRawFrame,
    InterimTranscriptionFrame,
    InterruptionFrame,
    StartFrame,
    TranscriptionFrame,
    TTSAudioRawFrame,
    TTSSpeakFrame,
    TTSStartedFrame,
    TTSStoppedFrame,
    UserStartedSpeakingFrame,
    UserStoppedSpeakingFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from agent.dialogue.controller import DialogueController, Session, TurnRecord, TurnSink
from agent.dialogue.phrases import Phrases
from agent.voice.audio import rms, split_sentences
from agent.voice.frames import AgentTurnEndedFrame, AgentTurnStartedFrame
from agent.voice.stages import (
    AgentTiming,
    CallerTiming,
    Sentence,
    SpeechLedger,
    TimedKB,
    TimedLLM,
    now,
)

SPEECH_RMS = 0.01  # input frames above this count as "the caller is still speaking"
EventHandler = Callable[[str, dict], None]


# ------------------------------------------------------------------ language policy
@dataclass
class LanguagePolicy:
    """Sticky per session: the first utterance sets the language; a later utterance
    switches it only when the STT is confident (`switch_threshold`). A `locked` policy
    never switches: the call language came from the CRM before the first word (owner
    decision 2026-10-04) and the detected language is only logged."""

    current: str = "ru"
    supported: tuple[str, ...] = ("ru", "uz")
    switch_threshold: float = 0.7
    locked: bool = False
    history: list[tuple[str, float]] = field(default_factory=list)

    def observe(self, lang: str | None, probability: float) -> str:
        self.history.append((lang or "?", probability))
        if self.locked:
            return self.current
        if lang in self.supported and lang != self.current and probability >= self.switch_threshold:
            logger.info(f"language switch {self.current} -> {lang} ({probability:.2f})")
            self.current = lang
        return self.current


# ------------------------------------------------------------------ sink wrapper
class VoiceTurnSink(TurnSink):
    def __init__(self, inner: TurnSink):
        self.inner = inner
        self.caller_stages: dict[str, int] = {}
        self.pending_agent: dict[int, TurnRecord] = {}
        self.agent_stages: dict[int, dict[str, int]] = {}
        self.posted: list[tuple[TurnRecord, dict[str, int]]] = []
        self.closed_session: Session | None = None
        self.finished = False

    # called by the controller (inside handle()) --------------------------------
    def on_turn(
        self, session: Session, turn: TurnRecord, stages: dict[str, int] | None = None
    ) -> None:
        if turn.speaker == "caller":
            self._post(session, turn, dict(self.caller_stages))
            self.caller_stages = {}
        else:
            self.pending_agent[turn.idx] = turn  # posted once its first audio chunk plays

    def on_close(self, session: Session, recording: str | None = None) -> None:
        self.closed_session = session  # the finish waits for the recording

    # called by the voice pipeline --------------------------------------------------
    def _post(self, session: Session, turn: TurnRecord, stages: dict[str, int]) -> None:
        self.posted.append((turn, stages))
        self.inner.on_turn(session, turn, stages or None)

    def set_agent_stages(self, idx: int, stages: dict[str, int]) -> None:
        self.agent_stages.setdefault(idx, {}).update(stages)

    def post_agent(self, session: Session, idx: int, **extra: int) -> None:
        """Post (or re-post: the CRM is idempotent on idx) an agent turn with its stages."""
        turn = self.pending_agent.pop(idx, None) or next(
            (t for t, _ in self.posted if t.idx == idx), None
        )
        if turn is None:
            return
        stages = self.agent_stages.setdefault(idx, {})
        stages.update(extra)
        self._post(session, turn, dict(stages))

    def flush(self, session: Session) -> None:
        for idx in sorted(self.pending_agent):
            self.post_agent(session, idx)

    def finish(self, session: Session, recording: str | None) -> None:
        if self.finished:
            return
        self.flush(session)
        self.inner.on_close(session, recording)
        self.finished = True


# ------------------------------------------------------------------ after the TTS
class SpeechTracker(FrameProcessor):
    """Sees what the TTS produced and what the transport played; updates the ledger."""

    def __init__(
        self,
        ledger: SpeechLedger,
        *,
        on_first_chunk: Callable[[Sentence], Awaitable[None]] | None = None,
        on_interruption: Callable[[Sentence | None, int | None], Awaitable[None]] | None = None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.ledger = ledger
        self._on_first_chunk = on_first_chunk
        self._on_interruption = on_interruption

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, TTSStartedFrame):
            self.ledger.on_tts_started()
        elif isinstance(frame, TTSAudioRawFrame):
            first = self.ledger.on_tts_audio(len(frame.audio), frame.sample_rate)
            if first is not None and self._on_first_chunk is not None:
                await self._on_first_chunk(first)
        elif isinstance(frame, TTSStoppedFrame):
            self.ledger.on_tts_stopped()
        elif isinstance(frame, BotStartedSpeakingFrame):
            self.ledger.on_bot_started()
        elif isinstance(frame, BotStoppedSpeakingFrame):
            self.ledger.on_bot_stopped()
        elif isinstance(frame, InterruptionFrame):
            sentence, elapsed = self.ledger.on_interruption()
            if sentence is not None:
                logger.info(
                    f"barge-in: interrupted after {elapsed} ms during sentence "
                    f"{sentence.index} of turn {sentence.turn_idx}: {sentence.text!r}"
                )
            if self._on_interruption is not None:
                await self._on_interruption(sentence, elapsed)
        await self.push_frame(frame, direction)


# ------------------------------------------------------------------ before the TTS
class DialogueProcessor(FrameProcessor):
    def __init__(
        self,
        *,
        controller: DialogueController,
        sink: VoiceTurnSink,
        llm: TimedLLM,
        kb: TimedKB,
        ledger: SpeechLedger,
        policy: LanguagePolicy | None = None,
        uz_phrases: Phrases | None = None,
        on_event: EventHandler | None = None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.controller = controller
        self.sink = sink
        self.llm = llm
        self.kb = kb
        self.ledger = ledger
        self.policy = policy or LanguagePolicy(current=controller.lang)
        self.uz_phrases = uz_phrases
        self._on_event = on_event or (lambda kind, payload: None)
        self._queue: asyncio.Queue[tuple[str, str, float] | None] = asyncio.Queue()
        self._worker: asyncio.Task | None = None
        self._caller = CallerTiming()
        self._ending = False
        self._unavailable_said = False
        # playback-side bookkeeping of the speech group being played
        self._group_playing: int | None = None
        self._group_last_turn: dict[int, int] = {}
        self._stops_seen = 0
        self.agent_timings: dict[int, AgentTiming] = {}
        self.transcripts: list[tuple[str, str, float]] = []

    @property
    def session(self) -> Session:
        return self.controller.session

    @property
    def agent_speaking(self) -> bool:
        return self._group_playing is not None

    def emit(self, kind: str, **payload) -> None:
        try:
            self._on_event(kind, payload)
        except Exception as exc:
            logger.warning(f"event handler failed: {exc}")

    # ------------------------------------------------------------------ frames
    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, StartFrame):
            await self.push_frame(frame, direction)
            self._worker = self.create_task(self._worker_loop())
            await self._speak_turns(self._greet())
            return
        if isinstance(frame, (EndFrame, CancelFrame)):
            await self._stop_worker()
            await self.push_frame(frame, direction)
            return
        if isinstance(frame, InputAudioRawFrame):
            if rms(frame.audio) > SPEECH_RMS:
                self._caller.last_speech = now()
        elif isinstance(frame, VADUserStartedSpeakingFrame):
            self._caller = CallerTiming(last_speech=self._caller.last_speech)
        elif isinstance(frame, VADUserStoppedSpeakingFrame):
            self._caller.vad_stop = now()
        elif isinstance(frame, UserStoppedSpeakingFrame):
            self._caller.turn_stop = now()
        elif isinstance(frame, UserStartedSpeakingFrame):
            self.emit("caller_started", bot_speaking=self.agent_speaking)
        elif isinstance(frame, InterimTranscriptionFrame):
            self.emit("partial", text=frame.text, language=self._lang_of(frame))
        elif isinstance(frame, TranscriptionFrame):
            self._caller.stt_final = now()
            self.sink.caller_stages = self._caller.stages()
            lang, prob = self._lang_of(frame), self._prob_of(frame)
            self.transcripts.append((frame.text, lang, prob))
            self.emit(
                "final",
                text=frame.text,
                language=lang,
                probability=prob,
                stages=dict(self.sink.caller_stages),
            )
            await self._queue.put((frame.text, lang, prob))
        elif isinstance(frame, BotStartedSpeakingFrame):
            await self._on_bot_started()
        elif isinstance(frame, BotStoppedSpeakingFrame):
            await self._on_bot_stopped()
        elif isinstance(frame, ErrorFrame):
            logger.error(f"pipeline error: {frame.error}")
        await self.push_frame(frame, direction)

    @staticmethod
    def _lang_of(frame) -> str:
        result = frame.result if isinstance(frame.result, dict) else {}
        if result.get("language"):
            return str(result["language"])
        return str(frame.language) if frame.language else "ru"

    @staticmethod
    def _prob_of(frame) -> float:
        result = frame.result if isinstance(frame.result, dict) else {}
        return float(result.get("probability", 1.0))

    # ------------------------------------------------------------------ playback side
    async def _on_bot_started(self) -> None:
        if self._group_playing is not None:
            return  # next sentence of the same group
        sentence = self.ledger.current or (self.ledger.spoken[-1] if self.ledger.spoken else None)
        self._group_playing = sentence.group if sentence else 0
        self._stops_seen = 0
        await self.push_frame(
            AgentTurnStartedFrame(turn_idx=self._group_last_turn.get(self._group_playing, -1)),
            FrameDirection.UPSTREAM,
        )

    async def _on_bot_stopped(self) -> None:
        if self._group_playing is not None:
            self._stops_seen += 1
            produced = [
                s
                for s in self.ledger.spoken
                if s.group == self._group_playing and s.audio_bytes > 0
            ]
            if not self.ledger.busy and self._stops_seen >= len(produced):
                await self._end_group()
        await self._maybe_end()

    async def _end_group(self) -> None:
        group = self._group_playing
        self._group_playing = None
        self._stops_seen = 0
        self.ledger.on_group_ended()
        turn_idx = self._group_last_turn.get(group, -1) if group is not None else -1
        await self.push_frame(AgentTurnEndedFrame(turn_idx=turn_idx), FrameDirection.UPSTREAM)
        self.emit("agent_turn_ended", turn_idx=turn_idx)

    # ------------------------------------------------------------------ worker
    async def _stop_worker(self) -> None:
        if self._worker is not None:
            await self.cancel_task(self._worker)
            self._worker = None

    async def _worker_loop(self) -> None:
        """Transcripts are handled one at a time, off the event loop, in arrival order.
        Interruptions never cancel this task: a reply in flight is still spoken."""
        while True:
            item = await self._queue.get()
            if item is None:
                return
            text, lang, prob = item
            try:
                turns = await asyncio.to_thread(self._handle, text, lang, prob)
            except Exception as exc:
                logger.exception(f"dialogue failed on {text!r}: {exc}")
                continue
            await self._speak_turns(turns)

    def _greet(self) -> list[TurnRecord]:
        if self.policy.current != self.controller.lang and self.uz_phrases is not None:
            # an Uzbek call: the disclosure in Uzbek; the caller's first words then get
            # the fixed "not yet available" line and a callback (see _handle)
            return [self.controller.start(self.uz_phrases, lang=self.policy.current)]
        return [self.controller.start()]

    def _handle(self, text: str, lang: str, prob: float) -> list[TurnRecord]:
        """Runs in a worker thread: the controller plus its stage timings."""
        session_lang = self.policy.observe(lang, prob)
        self.emit("language", detected=lang, probability=prob, session=session_lang)
        self.llm.reset()
        self.kb.reset()
        started = now()
        if session_lang != self.controller.lang and self.uz_phrases is not None:
            # the Uzbek branch: no KB, no models yet — the fixed line, then a callback
            if self.session.awaiting_callback or self._unavailable_said:
                turns = self.controller.handle(text)
            else:
                self._unavailable_said = True
                turns = self.controller.language_unavailable(session_lang, self.uz_phrases, text)
        else:
            turns = self.controller.handle(text)
        timing = AgentTiming(
            handle_s=now() - started,
            llm_first_ms=self.llm.first_ms,
            llm_total_s=self.llm.total_s,
            kb_s=self.kb.spent_s,
        )
        for turn in turns:
            if turn.speaker == "agent":
                self.agent_timings[turn.idx] = timing
                self.sink.set_agent_stages(turn.idx, timing.stages())
        return turns

    # ------------------------------------------------------------------ speaking
    async def _speak_turns(self, turns: list[TurnRecord]) -> None:
        agent_turns = [t for t in turns if t.speaker == "agent"]
        if agent_turns:
            group = self.ledger.new_group()
            self._group_last_turn[group] = agent_turns[-1].idx
        for turn in agent_turns:
            sentences = split_sentences(turn.text)
            self.emit("agent", turn=turn, sentences=sentences)
            for index, sentence in enumerate(sentences):
                self.ledger.push(turn.idx, index, sentence)
                await self.push_frame(TTSSpeakFrame(sentence, append_to_context=False))
            if not sentences:  # nothing to say: post the turn right away
                self.sink.post_agent(self.session, turn.idx)
        if self.session.closed:
            self._ending = True
            await self._maybe_end()

    async def _post_agent(self, idx: int, **extra: int) -> None:
        """CRM posts are blocking HTTP: keep them off the event loop, and never let a
        CRM failure break the call (the session is finished with everything at the end)."""
        try:
            await asyncio.to_thread(self.sink.post_agent, self.session, idx, **extra)
        except Exception as exc:
            logger.error(f"posting agent turn {idx} failed: {exc}")

    async def on_first_chunk(self, sentence: Sentence) -> None:
        """Called by the SpeechTracker when a sentence's first audio leaves the TTS."""
        if sentence.index == 0 and sentence.first_chunk_ms is not None:
            await self._post_agent(sentence.turn_idx, tts_first_chunk_ms=sentence.first_chunk_ms)
            self.emit("tts_first_chunk", turn_idx=sentence.turn_idx, ms=sentence.first_chunk_ms)

    async def on_interruption(self, sentence: Sentence | None, elapsed_ms: int | None) -> None:
        """Called by the SpeechTracker: the caller barged in. The group is over."""
        if self._group_playing is not None:
            await self._end_group()
        if sentence is None:
            return
        await self._post_agent(sentence.turn_idx, interrupted_after_ms=elapsed_ms or 0)
        self.emit(
            "interrupted",
            turn_idx=sentence.turn_idx,
            sentence=sentence.index,
            text=sentence.text,
            elapsed_ms=elapsed_ms,
        )

    async def _maybe_end(self) -> None:
        """The session is over once the controller closed it and the last sentence has
        been played; then ask the task to end (EndFrame flows through every processor,
        so the recorder and the transports shut down in order)."""
        if not self._ending or self.ledger.busy or self.agent_speaking:
            return
        self._ending = False
        logger.info("session closed; ending the pipeline")
        await self.push_frame(EndTaskFrame(), FrameDirection.UPSTREAM)
