"""VAD segmentation on a synthetic file; a full scripted session through the WAV
transport (turn flow, stage latencies, recording lifecycle, sink hand-off)."""

from __future__ import annotations

import asyncio

from agent.tests.voice.conftest import AGES, BYE, INTERRUPT, NO, OPENING, line, run_wav_session
from agent.voice.audio import duration_s, load_mono16k, read_wav, rms, silence, split_stereo
from agent.voice.config import VADConfig
from agent.voice.vad import segment_pcm


def test_vad_segmentation_on_synthetic_file():
    """Three utterances with silence around them -> three segments whose boundaries sit
    within the VAD's own reaction times (start_secs + loudness gate; stop_secs)."""
    rate = 16000
    parts = [silence(1.0, rate)]
    expected: list[tuple[float, float]] = []
    t = 1.0
    for wav, gap in ((AGES, 1.5), (NO, 1.5), (INTERRUPT, 1.0)):
        pcm = load_mono16k(wav)
        d = duration_s(pcm, rate)
        expected.append((t, t + d))
        parts += [pcm, silence(gap, rate)]
        t += d + gap
    config = VADConfig()
    segments = asyncio.run(segment_pcm(b"".join(parts), config, rate))
    assert len(segments) == 3, segments
    for seg, (start, end) in zip(segments, expected, strict=True):
        assert start + 0.1 <= seg.start_s <= start + 0.45, (seg, start)
        # the files end with a little silence of their own, hence the wider lower bound
        assert end + config.stop_secs - 0.3 <= seg.end_s <= end + config.stop_secs + 0.35, (
            seg,
            end,
        )


def test_scripted_session_reaches_a_verdict_with_stages_and_recording(tmp_path, voice_kb):
    lines = [line(OPENING), line(AGES), line(BYE)]
    transcripts = ["Мы с мужем планируем восемь месяцев.", "Мне 32, мужу 35.", "До свидания."]
    result, session = run_wav_session(
        lines=lines, transcripts=transcripts, tmp_path=tmp_path, kb=voice_kb, out_wav=True
    )
    s = result.session
    assert s.closed and s.state == "CLOSE"
    assert [t.text for t in s.turns if t.speaker == "caller"] == transcripts
    agent_turns = result.agent_turns
    assert len(agent_turns) == 4  # greeting, intro+age question, pregnancies question, goodbye
    assert agent_turns[-1].text.startswith("Спасибо за звонок")

    # every caller turn carries VAD and STT stage latencies, every agent turn the
    # rules/LLM/TTS ones; the greeting only has its TTS first chunk
    stages = result.stages_by_idx
    for turn in s.turns:
        assert turn.idx in stages, turn
        if turn.speaker == "caller":
            assert {"vad_end_ms", "stt_final_ms"} <= set(stages[turn.idx])
        elif turn.idx > 0:
            assert {"rules_retrieval_ms", "llm_first_token_ms", "tts_first_chunk_ms"} <= set(
                stages[turn.idx]
            )
        else:
            assert "tts_first_chunk_ms" in stages[0]
    # VAD end-of-turn ~ stop_secs (scaled by the transport speed)
    vad_end = [stages[t.idx]["vad_end_ms"] for t in s.turns if t.speaker == "caller"]
    assert all(80 <= v <= 500 for v in vad_end), vad_end

    # caller lines were played only after the agent had finished its turn
    ended = [p["turn_idx"] for k, p in result.events if k == "agent_turn_ended"]
    assert ended[:3] == [0, 2, 4]
    played = session.transport.input().events
    assert [e.label for e in played] == [OPENING.stem, AGES.stem, BYE.stem]

    # recording: two channels, caller left, agent right, covering the whole session
    rec = result.recording
    assert rec is not None and rec.path.exists() and rec.channels == 2
    pcm, rate, channels = read_wav(rec.path)
    assert channels == 2 and rate == 16000
    left, right = split_stereo(pcm)
    assert rms(left) > 0.005 and rms(right) > 0.02
    total_speech = sum(duration_s(load_mono16k(w), 16000) for w in (OPENING, AGES, BYE))
    assert duration_s(left, 16000) >= total_speech
    # the caller channel is silent while the greeting plays; the agent channel is not
    greeting_s = min(3.0, session.tts.duration_for(agent_turns[0].text))
    head = int(greeting_s * 16000) * 2
    assert rms(left[: head // 2]) < 0.005 and rms(right[:head]) > 0.02

    # the sink got the recording path at finish, after the last turn
    sink = session.sink.inner
    assert sink.closed is s and sink.recording == str(rec.path)
    assert len(sink.turns) >= len(s.turns) and all(i in sink.stages for i in stages)
    assert (tmp_path / "agent.wav").exists()


def test_session_without_recording_and_with_early_goodbye(tmp_path, voice_kb):
    result, _session = run_wav_session(
        lines=[line(BYE)],
        transcripts=["До свидания."],
        tmp_path=tmp_path,
        kb=voice_kb,
        record=False,
    )
    s = result.session
    assert result.recording is None and s.closed
    assert s.escalation is not None and s.escalation.reason == "other"
    assert result.sink.finished and result.sink.inner.recording is None
