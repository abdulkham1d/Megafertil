"""Assemble and run one voice session.

    transport.input -> VAD -> STT -> user turn -> dialogue -> TTS -> tracker -> recorder
    -> transport.output

`VoiceSession.run()` blocks until the dialogue closes (goodbye / callback captured) or
the caller script ends, then writes the recording and finishes the CRM call.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from loguru import logger
from pipecat.audio.vad.vad_analyzer import VADAnalyzer
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.audio.vad_processor import VADProcessor
from pipecat.processors.frame_processor import FrameProcessor
from pipecat.services.stt_service import STTService
from pipecat.services.tts_service import TTSService
from pipecat.transports.base_transport import BaseTransport
from pipecat.turns.user_start import VADUserTurnStartStrategy
from pipecat.turns.user_stop import SpeechTimeoutUserTurnStopStrategy
from pipecat.turns.user_turn_processor import UserTurnProcessor
from pipecat.turns.user_turn_strategies import UserTurnStrategies

from agent.config import AgentConfig
from agent.dialogue.controller import DialogueController, Session, TurnSink
from agent.dialogue.phrases import load_phrases
from agent.kb import KBSearch
from agent.llm import ChatBackend
from agent.rules.routing import RoutingTable
from agent.voice.config import VoiceConfig
from agent.voice.dialogue import (
    DialogueProcessor,
    EventHandler,
    LanguagePolicy,
    SpeechTracker,
    VoiceTurnSink,
)
from agent.voice.recording import RecordingResult, SessionRecorder
from agent.voice.stages import SpeechLedger, TimedKB, TimedLLM
from agent.voice.vad import make_vad_analyzer


@dataclass
class SessionResult:
    session: Session
    recording: RecordingResult | None
    sink: VoiceTurnSink
    ledger: SpeechLedger
    transcripts: list[tuple[str, str, float]]
    events: list[tuple[str, dict]] = field(default_factory=list)

    @property
    def agent_turns(self):
        return [t for t in self.session.turns if t.speaker == "agent"]

    @property
    def stages_by_idx(self) -> dict[int, dict[str, int]]:
        out: dict[int, dict[str, int]] = {}
        for turn, stages in self.sink.posted:
            out.setdefault(turn.idx, {}).update(stages)
        return out


class VoiceSession:
    def __init__(
        self,
        *,
        transport: BaseTransport,
        stt: STTService,
        tts: TTSService,
        llm: ChatBackend,
        kb: KBSearch,
        sink: TurnSink,
        config: VoiceConfig | None = None,
        agent_config: AgentConfig | None = None,
        table: RoutingTable | None = None,
        vad_analyzer: VADAnalyzer | None = None,
        record: bool = True,
        recording_stem: str | None = None,
        on_event: EventHandler | None = None,
        call_lang: str | None = None,
    ):
        """`call_lang` is the call language looked up in the CRM before the first word
        (`agent.crm_client.call_language`); it is then fixed for the call. Without it the
        language follows the STT (the Phase 2a policy, kept for the WAV fixtures)."""
        self.config = config or VoiceConfig()
        self.agent_config = agent_config or AgentConfig(lang=self.config.lang)
        self.transport = transport
        self.events: list[tuple[str, dict]] = []

        def capture(kind: str, payload: dict) -> None:
            self.events.append((kind, payload))
            if on_event is not None:
                on_event(kind, payload)

        self.llm = TimedLLM(llm)
        self.kb = TimedKB(kb)
        self.sink = VoiceTurnSink(sink)
        self.controller = DialogueController(
            lang=self.config.lang,
            llm=self.llm,
            kb=self.kb,
            phrases=load_phrases(self.config.lang),
            config=self.agent_config,
            table=table,
            sink=self.sink,
            rephrase_with_llm=False,
        )
        self.ledger = SpeechLedger()
        self.dialogue = DialogueProcessor(
            controller=self.controller,
            sink=self.sink,
            llm=self.llm,
            kb=self.kb,
            ledger=self.ledger,
            policy=LanguagePolicy(
                current=call_lang or self.config.lang,
                supported=self.config.stt.languages,
                switch_threshold=self.config.stt.switch_threshold,
                locked=call_lang is not None,
            ),
            uz_phrases=load_phrases("uz"),
            on_event=capture,
            name="Dialogue",
        )
        self.tracker = SpeechTracker(
            self.ledger,
            on_first_chunk=self.dialogue.on_first_chunk,
            on_interruption=self.dialogue.on_interruption,
            name="SpeechTracker",
        )
        self.recorder = (
            SessionRecorder(
                self.config.recordings_dir,
                sample_rate=self.config.recording_sample_rate,
                stem=recording_stem,
            )
            if record
            else None
        )
        self.vad = VADProcessor(
            vad_analyzer=vad_analyzer
            or make_vad_analyzer(self.config.vad, self.config.in_sample_rate)
        )
        self.user_turn = UserTurnProcessor(
            user_turn_strategies=UserTurnStrategies(
                start=[VADUserTurnStartStrategy()],
                stop=[
                    SpeechTimeoutUserTurnStopStrategy(
                        user_speech_timeout=self.config.vad.user_speech_timeout_s
                    )
                ],
            ),
        )
        self.stt = stt
        self.tts = tts
        self.pipeline = Pipeline(self.processors())
        self.task = PipelineTask(
            self.pipeline,
            params=PipelineParams(
                audio_in_sample_rate=self.config.in_sample_rate,
                audio_out_sample_rate=self.config.out_sample_rate,
            ),
            idle_timeout_secs=self.config.idle_timeout_s,
            enable_rtvi=False,
            enable_turn_tracking=False,
        )

    def processors(self) -> list[FrameProcessor]:
        chain: list[FrameProcessor] = [
            self.transport.input(),
            self.vad,
            self.stt,
            self.user_turn,
            self.dialogue,
            self.tts,
            self.tracker,
        ]
        if self.recorder is not None:
            chain.append(self.recorder.processor)
        chain.append(self.transport.output())
        return chain

    async def run(self) -> SessionResult:
        runner = PipelineRunner(handle_sigint=False)
        try:
            await runner.run(self.task)
        finally:
            recording = None
            if self.recorder is not None:
                recording = await self.recorder.stop()
            session = self.controller.session
            if not session.closed:
                from agent.dialogue.controller import Escalation

                session.escalation = session.escalation or Escalation(
                    "other", "voice session ended"
                )
                self.controller._close()  # the controller's own close path
            path: Path | None = recording.path if recording else None
            try:
                self.sink.finish(session, str(path) if path else None)
            except Exception as exc:
                logger.error(f"CRM finish failed: {exc}")
        return SessionResult(
            session=session,
            recording=recording,
            sink=self.sink,
            ledger=self.ledger,
            transcripts=list(self.dialogue.transcripts),
            events=list(self.events),
        )
