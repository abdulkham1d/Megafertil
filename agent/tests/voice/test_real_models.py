"""The automated voice session with the real CPU models (faster-whisper small int8 +
Piper ru_RU-denis-medium) and the fake LLM, driven by the plumbing fixtures through the
WAV transport. Opt-in: the models are ~460 MB + ~60 MB downloads into models/.

    VOICE_MODELS=1 uv run pytest agent/tests/voice/test_real_models.py -s

It prints the per-stage CPU latencies (the "before GPU" baseline, docs/DECISIONS.md).
"""

from __future__ import annotations

import asyncio
import os
import statistics

import pytest

from agent.crm_client import MemorySink
from agent.llm.fake import FakeBackend
from agent.voice.config import FIXTURES_DIR, VoiceConfig
from agent.voice.session import VoiceSession
from agent.voice.transports import CallerScript, wav_transport

pytestmark = pytest.mark.voice_models


def _models_wanted() -> bool:
    return os.environ.get("VOICE_MODELS") == "1"


@pytest.mark.skipif(not _models_wanted(), reason="opt-in: VOICE_MODELS=1 (downloads < 1 GB)")
def test_fake_backend_drives_a_full_voice_session(tmp_path, voice_kb):
    from agent.voice.stt import LocalWhisperSTT
    from agent.voice.tts import make_piper_tts

    config = VoiceConfig(recordings_dir=tmp_path, idle_timeout_s=90)
    script = CallerScript.load(FIXTURES_DIR / "session_ru.yaml")
    transport = wav_transport(
        script, out_sample_rate=config.out_sample_rate, output_path=tmp_path / "agent.wav"
    )
    session = VoiceSession(
        transport=transport,
        stt=LocalWhisperSTT(config.stt),
        tts=make_piper_tts(config.tts),
        llm=FakeBackend(),
        kb=voice_kb,
        sink=MemorySink(),
        config=config,
        recording_stem="fake-session",
    )
    result = asyncio.run(session.run())
    s = result.session

    # the verdict, the product answer and the close — all from the KB, all spoken
    assert s.closed and s.outcome == "recommend_product", (s.outcome, s.escalation)
    spoken = [t.kb_number for t in result.agent_turns if t.kb_number]
    assert 79 in spoken and 512 in spoken and spoken[-1] == 9, spoken
    assert result.ledger.interrupted, "the verdict was interrupted by the caller"

    # every caller line was transcribed and identified as Russian
    assert len(result.transcripts) == 10, result.transcripts
    assert all(lang == "ru" for _t, lang, _p in result.transcripts)

    # stages on every turn, recording on disk
    stages = result.stages_by_idx
    for turn in s.turns:
        assert turn.idx in stages, turn
    assert result.recording is not None and result.recording.channels == 2

    # the "before GPU" numbers
    caller = [stages[t.idx] for t in s.turns if t.speaker == "caller"]
    agent = [stages[t.idx] for t in s.turns if t.speaker == "agent" and t.idx > 0]
    report = {
        "vad_end_ms": statistics.median(c["vad_end_ms"] for c in caller),
        "stt_final_ms": statistics.median(c["stt_final_ms"] for c in caller),
        "rules_retrieval_ms": statistics.median(a["rules_retrieval_ms"] for a in agent),
        "llm_first_token_ms": statistics.median(a.get("llm_first_token_ms", 0) for a in agent),
        "tts_first_chunk_ms": statistics.median(a["tts_first_chunk_ms"] for a in agent),
    }
    print("\nCPU baseline (medians, ms):", report)
    # barge-in reaction with the real TTS: caller speech onset -> last audio written
    barge = next(e for e in transport.input().events if e.label == "interrupt")
    writes = transport.output().writes
    if barge.onset_monotonic is not None and writes:
        stopped_at = max(t for t, _ in writes if t < barge.onset_monotonic + 1.0)
        reaction_ms = (stopped_at - barge.onset_monotonic) * 1000
        print(f"barge-in reaction (real Piper): {reaction_ms:.0f} ms")
    for text, lang, prob in result.transcripts:
        print(f"  [{lang} {prob:.2f}] {text}")
    assert report["stt_final_ms"] > 0 and report["tts_first_chunk_ms"] > 0
