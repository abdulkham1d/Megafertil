"""Pipeline assembly, transport swap, helpers (no audio is played here)."""

from __future__ import annotations

import pytest
from pipecat.processors.audio.audio_buffer_processor import AudioBufferProcessor
from pipecat.processors.audio.vad_processor import VADProcessor
from pipecat.turns.user_turn_processor import UserTurnProcessor

from agent.crm_client import MemorySink
from agent.llm.fake import FakeBackend
from agent.voice.audio import split_sentences
from agent.voice.config import VoiceConfig
from agent.voice.dialogue import DialogueProcessor, LanguagePolicy, SpeechTracker
from agent.voice.session import VoiceSession
from agent.voice.stt import ScriptedSTT, pick_language
from agent.voice.transports import (
    CallerLine,
    CallerScript,
    WavFileTransport,
    WavInputTransport,
    WavOutputTransport,
    make_transport,
)
from agent.voice.tts import ToneTTS


def build(transport, kb, record=True):
    return VoiceSession(
        transport=transport,
        stt=ScriptedSTT([]),
        tts=ToneTTS(),
        llm=FakeBackend(),
        kb=kb,
        sink=MemorySink(),
        config=VoiceConfig(out_sample_rate=16000),
        record=record,
    )


def test_pipeline_assembly_order(voice_kb):
    transport = make_transport("wav", script=None, out_sample_rate=16000)
    session = build(transport, voice_kb)
    kinds = [type(p) for p in session.processors()]
    assert kinds == [
        WavInputTransport,
        VADProcessor,
        ScriptedSTT,
        UserTurnProcessor,
        DialogueProcessor,
        ToneTTS,
        SpeechTracker,
        AudioBufferProcessor,
        WavOutputTransport,
    ]
    without = build(
        make_transport("wav", script=None, out_sample_rate=16000), voice_kb, record=False
    )
    assert AudioBufferProcessor not in [type(p) for p in without.processors()]
    assert session.controller.lang == "ru" and session.controller.rephrase_with_llm is False


def test_transport_swap_keeps_the_pipeline_identical(voice_kb, monkeypatch):
    """`local` (mic + speakers) and `wav` are interchangeable: only the two ends differ.
    PyAudio is stubbed so no device is opened."""
    import pipecat.transports.local.audio as local_audio

    class FakePyAudio:
        def open(self, **kwargs):
            raise AssertionError("no device should be opened during assembly")

    monkeypatch.setattr(local_audio.pyaudio, "PyAudio", FakePyAudio)
    local = make_transport("local", out_sample_rate=16000)
    wav = make_transport("wav", script=None, out_sample_rate=16000)
    assert isinstance(local, local_audio.LocalAudioTransport) and isinstance(wav, WavFileTransport)
    inner_local = [type(p).__name__ for p in build(local, voice_kb).processors()][1:-1]
    inner_wav = [type(p).__name__ for p in build(wav, voice_kb).processors()][1:-1]
    assert inner_local == inner_wav
    assert isinstance(local.input(), local_audio.LocalAudioInputTransport)
    assert isinstance(local.output(), local_audio.LocalAudioOutputTransport)
    with pytest.raises(ValueError):
        make_transport("sip")


def test_caller_script_from_yaml(tmp_path):
    (tmp_path / "a.wav").write_bytes(b"")
    (tmp_path / "script.yaml").write_text(
        "tail_s: 4\nlines:\n  - {wav: a.wav, after: start, delay_s: 1.5, label: first}\n"
        "  - {wav: a.wav}\n  - {wav: a.wav, after: bot_started, delay_s: 0.7}\n",
        encoding="utf-8",
    )
    script = CallerScript.load(tmp_path / "script.yaml")
    assert script.tail_s == 4 and len(script.lines) == 3
    assert script.lines[0] == CallerLine(tmp_path / "a.wav", "start", 1.5, "first")
    assert script.lines[1].after == "bot_stopped" and script.lines[1].delay_s == 0.5
    assert script.lines[2].after == "bot_started"
    with pytest.raises(ValueError):
        CallerLine(tmp_path / "a.wav", after="whenever")


def test_split_sentences_for_tts():
    text = (
        "По вашей ситуации специалисты рекомендуют Мега Фертил. Комплекс становится "
        "решением в таких случаях. При АМГ < 0.2 нужен врач! Если у вас есть вопросы, я отвечу."
    )
    assert split_sentences(text) == [
        "По вашей ситуации специалисты рекомендуют Мега Фертил.",
        "Комплекс становится решением в таких случаях.",
        "При АМГ < 0.2 нужен врач!",
        "Если у вас есть вопросы, я отвечу.",
    ]
    assert split_sentences("  ") == [] and split_sentences("Одно предложение") == [
        "Одно предложение"
    ]


def test_language_policy_is_sticky_but_switches_when_confident():
    policy = LanguagePolicy(current="ru", switch_threshold=0.7)
    assert policy.observe("uz", 0.5) == "ru"  # not confident: stays
    assert policy.observe("en", 0.99) == "ru"  # unsupported: stays
    assert policy.observe("uz", 0.9) == "uz"  # switch allowed
    assert policy.observe("ru", 0.4) == "uz"  # sticky
    assert policy.observe("ru", 0.8) == "ru"
    assert len(policy.history) == 5


def test_pick_language_restricts_to_served_languages():
    probs = [("en", 0.5), ("uz", 0.3), ("ru", 0.15), ("kk", 0.05)]
    assert pick_language(probs, ("ru", "uz"), "ru") == ("uz", 0.3)
    assert pick_language([("en", 1.0)], ("ru", "uz"), "ru") == ("ru", 0.0)
