"""Barge-in: caller speech during agent speech stops the TTS within 300 ms of the speech
onset; the cut sentence is logged as interrupted; the caller is still heard. Runs at
real-time speed, because the budget is a wall-clock number."""

from __future__ import annotations

from agent.tests.voice.conftest import BYE, INTERRUPT, OPENING, line, run_wav_session
from agent.voice.audio import duration_s, load_mono16k

BUDGET_S = 0.3


def test_barge_in_stops_tts_within_budget_and_logs_the_sentence(tmp_path, voice_kb):
    # the agent's reply to the opening is the intake intro + first question, several
    # seconds of tone at 0.3 s/word; the caller interrupts 0.8 s into it
    lines = [
        line(OPENING),
        line(INTERRUPT, after="bot_started", delay_s=0.8),
        line(BYE),
    ]
    transcripts = [
        "Мы с мужем планируем восемь месяцев.",
        "Подождите, у меня вопрос.",
        "До свидания.",
    ]
    result, session = run_wav_session(
        lines=lines,
        transcripts=transcripts,
        tmp_path=tmp_path,
        kb=voice_kb,
        speed=1.0,
        seconds_per_word=0.3,
        record=False,
    )
    ledger = result.ledger
    assert len(ledger.interrupted) == 1, [s.text for s in ledger.interrupted]
    cut = ledger.interrupted[0]
    assert cut.interrupted and cut.turn_idx == 2  # the intake intro turn
    interrupted_events = [p for k, p in result.events if k == "interrupted"]
    assert interrupted_events and interrupted_events[0]["text"] == cut.text
    assert (
        interrupted_events[0]["elapsed_ms"] is not None and interrupted_events[0]["elapsed_ms"] > 0
    )

    # timing: from the first chunk of caller speech to the last audio the transport wrote
    playback = session.transport.input().events
    barge = next(e for e in playback if e.label == INTERRUPT.stem)
    assert barge.onset_monotonic is not None
    writes = session.transport.output().writes
    stopped_at = max(t for t, _ in writes if t < barge.onset_monotonic + 1.0)
    reaction = stopped_at - barge.onset_monotonic
    assert 0.0 <= reaction <= BUDGET_S, f"TTS stopped {reaction * 1000:.0f} ms after speech onset"
    # nothing of that turn was written after the reaction point until the caller was heard
    interrupt_len = duration_s(load_mono16k(INTERRUPT), 16000)
    quiet_until = barge.onset_monotonic + interrupt_len
    assert not [t for t, _ in writes if stopped_at < t < quiet_until]

    # the caller was heard: the interrupting utterance became a caller turn and was
    # answered; the session still closed on the goodbye
    caller_texts = [t.text for t in result.session.turns if t.speaker == "caller"]
    assert caller_texts == transcripts
    assert result.session.closed
    stages = result.stages_by_idx
    assert stages[2].get("interrupted_after_ms", 0) > 0
    assert ledger.dropped >= 0


def test_barge_in_reaction_time_is_reported(tmp_path, voice_kb, capsys):
    """The measured reaction (speech onset -> last audio written) is printed so the
    number lands in the test log; the assertion above already bounds it."""
    lines = [line(OPENING), line(INTERRUPT, after="bot_started", delay_s=0.6), line(BYE)]
    result, session = run_wav_session(
        lines=lines,
        transcripts=["Мы с мужем планируем восемь месяцев.", "Подождите.", "До свидания."],
        tmp_path=tmp_path,
        kb=voice_kb,
        speed=1.0,
        seconds_per_word=0.3,
        record=False,
    )
    barge = next(e for e in session.transport.input().events if e.label == INTERRUPT.stem)
    writes = session.transport.output().writes
    stopped_at = max(t for t, _ in writes if t < barge.onset_monotonic + 1.0)
    reaction_ms = (stopped_at - barge.onset_monotonic) * 1000
    print(f"barge-in reaction: {reaction_ms:.0f} ms (budget {BUDGET_S * 1000:.0f} ms)")
    assert reaction_ms <= BUDGET_S * 1000
    assert result.ledger.interrupted and result.session.closed
