"""Voice test fixtures: everything runs on the fake LLM, the scripted STT and the tone
TTS through the WAV transport — CPU only, no model download. The plumbing fixtures
(agent/voice/fixtures/*.wav) supply real speech for the VAD."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from loguru import logger

from agent.crm_client import MemorySink
from agent.kb import InMemoryKB
from agent.llm.fake import FakeBackend
from agent.voice.config import FIXTURES_DIR, VoiceConfig
from agent.voice.session import SessionResult, VoiceSession
from agent.voice.stt import ScriptedSTT
from agent.voice.transports import CallerLine, CallerScript, wav_transport
from agent.voice.tts import ToneTTS

FX = FIXTURES_DIR
OPENING = FX / "plumbing_ru_01_opening.wav"
AGES = FX / "plumbing_ru_02_ages.wav"
BYE = FX / "plumbing_ru_09_bye.wav"
INTERRUPT = FX / "plumbing_ru_10_interrupt.wav"
NO = FX / "plumbing_ru_11_no.wav"


@pytest.fixture(autouse=True)
def quiet_loguru():
    logger.remove()
    logger.add(lambda _m: None, level="ERROR")
    yield


@pytest.fixture(scope="session")
def voice_kb() -> InMemoryKB:
    return InMemoryKB.from_json()


def line(
    wav: Path, after: str = "bot_stopped", delay_s: float = 0.2, label: str = ""
) -> CallerLine:
    return CallerLine(wav, after=after, delay_s=delay_s, label=label or wav.stem)


def run_wav_session(
    *,
    lines: list[CallerLine],
    transcripts: list,
    tmp_path: Path,
    kb: InMemoryKB,
    speed: float = 3.0,
    seconds_per_word: float = 0.08,
    tail_s: float = 3.0,
    idle_timeout_s: float = 25.0,
    record: bool = True,
    sink=None,
    llm=None,
    tts: ToneTTS | None = None,
    out_wav: bool = False,
    call_lang: str | None = None,
) -> tuple[SessionResult, VoiceSession]:
    script = CallerScript(tuple(lines), tail_s=tail_s)
    transport = wav_transport(
        script,
        out_sample_rate=16000,
        output_path=tmp_path / "agent.wav" if out_wav else None,
        speed=speed,
    )
    config = VoiceConfig(
        out_sample_rate=16000, recordings_dir=tmp_path, idle_timeout_s=idle_timeout_s
    )
    session = VoiceSession(
        transport=transport,
        stt=ScriptedSTT(transcripts),
        tts=tts or ToneTTS(sample_rate=16000, seconds_per_word=seconds_per_word),
        llm=llm or FakeBackend(),
        kb=kb,
        sink=sink or MemorySink(),
        config=config,
        record=record,
        recording_stem="test",
        call_lang=call_lang,
    )
    result = asyncio.run(session.run())
    return result, session
