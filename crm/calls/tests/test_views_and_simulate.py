from __future__ import annotations

import io
import random
import wave
from itertools import pairwise

import pytest
from django.core.management import call_command
from django.test import Client
from django.urls import reverse

from calls.models import Call, Turn
from calls.services import RecordingUpload, finish_call
from calls.simulation import build_transcript, silent_wav, turn_timestamps
from calls.views import parse_range
from core.choices import CallOutcome, DialogueState
from escalations.models import Escalation
from kb.models import KBEntry
from leads.models import Lead

# ------------------------------------------------------------------ recording view


@pytest.mark.parametrize(
    ("header", "size", "expected"),
    [
        (None, 100, None),
        ("bytes=0-9", 100, (0, 9)),
        ("bytes=90-", 100, (90, 99)),
        ("bytes=-10", 100, (90, 99)),
        ("bytes=0-500", 100, (0, 99)),
        ("bytes=200-300", 100, None),
        ("garbage", 100, None),
        ("bytes=0-9", 0, None),
    ],
)
def test_parse_range(header, size, expected):
    assert parse_range(header, size) == expected


@pytest.mark.django_db
def test_recording_view_streams_with_ranges(admin_client, call):
    data = bytes(range(256))
    finish_call(
        call,
        outcome=CallOutcome.VOICEMAIL,
        final_state=DialogueState.GREETING,
        recording=RecordingUpload(data),
    )
    url = reverse("calls:recording", args=[call.pk])
    full = admin_client.get(url)
    assert full.status_code == 200 and full.content == data
    assert full["Accept-Ranges"] == "bytes" and full["Content-Type"] == "audio/wav"
    part = admin_client.get(url, HTTP_RANGE="bytes=10-19")
    assert part.status_code == 206 and part.content == data[10:20]
    assert part["Content-Range"] == "bytes 10-19/256"


@pytest.mark.django_db
def test_recording_view_auth_and_404(admin_client, consultant_client, call):
    url = reverse("calls:recording", args=[call.pk])
    assert Client().get(url).status_code == 302  # to admin login
    assert admin_client.get(url).status_code == 404  # no recording yet
    finish_call(
        call,
        outcome=CallOutcome.VOICEMAIL,
        final_state=DialogueState.GREETING,
        recording=RecordingUpload(b"abc"),
    )
    assert consultant_client.get(url).status_code == 200  # consultants can view calls
    call.recording_url = "local://calls/missing.wav"
    call.save()
    assert admin_client.get(url).status_code == 404


# ------------------------------------------------------------------ simulation


def test_silent_wav_is_valid():
    data = silent_wav(seconds=0.5, sample_rate=8000)
    with wave.open(io.BytesIO(data)) as w:
        assert w.getnchannels() == 1 and w.getframerate() == 8000 and w.getsampwidth() == 2
        assert w.getnframes() == 4000


@pytest.mark.parametrize("lang", ["uz", "ru"])
@pytest.mark.parametrize(
    "outcome",
    [o for o in CallOutcome.values if o not in (CallOutcome.NO_ANSWER, CallOutcome.VOICEMAIL)],
)
def test_transcripts_follow_state_machine(lang, outcome):
    for seed in range(5):
        turns = build_transcript(lang, outcome, random.Random(seed))
        assert 8 <= len(turns) <= 12
        assert turns[0].speaker == "agent" and turns[0].state == "GREETING"
        assert "avtomatik" in turns[0].text or "автоматическая" in turns[0].text  # rule 6
        assert turns[-1].state == "CLOSE"
        states = [t.state for t in turns]
        order = ["GREETING", "LISTEN", "INTAKE", "RULES", "QA", "CLOSE"]
        assert [s for s in order if s in states] == sorted(set(states), key=order.index)
        speakers = [t.speaker for t in turns]
        assert all(a != b for a, b in pairwise(speakers))  # strictly alternating
        if outcome == CallOutcome.RECOMMEND_PRODUCT:
            assert turns[-1].kb_number == 9  # rule 8: no-guarantee close
        verdict = next(t for t in turns if t.state == "RULES")
        assert verdict.speaker == "agent"
        assert (verdict.kb_number is None) == (outcome == CallOutcome.ESCALATE_QA)


def test_transcripts_for_unanswered_outcomes():
    assert build_transcript("ru", CallOutcome.NO_ANSWER, random.Random(0)) == []
    vm = build_transcript("uz", CallOutcome.VOICEMAIL, random.Random(0))
    assert len(vm) == 1 and vm[0].state == "GREETING"


def test_turn_timestamps_increase():
    from django.utils import timezone

    stamps = turn_timestamps(timezone.now(), 5, random.Random(1))
    assert len(stamps) == 5 and all(a < b for a, b in pairwise(stamps))


@pytest.mark.django_db
def test_simulate_call_command_uz_and_ru(local_recordings):
    call_command("simulate_call", lang="uz", outcome="recommend_product", seed=1)
    call_command("simulate_call", lang="ru", outcome="escalate_human", seed=2)
    assert Call.objects.count() == 2
    assert KBEntry.objects.count() == 13  # seeded once
    uz = Call.objects.get(language_detected="uz")
    ru = Call.objects.get(language_detected="ru")
    assert 8 <= uz.turns.count() <= 12 and 8 <= ru.turns.count() <= 12
    assert uz.recording_url and ru.recording_url and uz.duration_s and ru.duration_s
    assert uz.outcome == "recommend_product" and ru.outcome == "escalate_human"
    assert uz.intake_json["months_trying"] == 8 and ru.intake_json["hard_stop"] == "tubal_blockage"
    assert Escalation.objects.filter(call=ru, resolved=False).count() == 1
    assert not Escalation.objects.filter(call=uz).exists()
    assert Lead.objects.count() == 2 and uz.lead is not None
    agent_turns = Turn.objects.filter(call=uz, speaker="agent", state__in=["RULES", "QA"])
    assert all(t.kb_entry_id is not None for t in agent_turns)
    stored = local_recordings / uz.recording_url.removeprefix("local://")
    with wave.open(str(stored)) as w:
        assert w.getnframes() > 0


@pytest.mark.django_db
def test_simulate_call_no_answer_and_reuse(local_recordings):
    call_command("simulate_call", lang="ru", outcome="no_answer", phone="+998901112233")
    call_command("simulate_call", lang="ru", outcome="voicemail", phone="+998901112233")
    assert Lead.objects.filter(phone="+998901112233").count() == 1
    no_answer = Call.objects.get(outcome="no_answer")
    assert no_answer.turns.count() == 0 and not no_answer.recording_url
    voicemail = Call.objects.get(outcome="voicemail")
    assert voicemail.turns.count() == 1 and voicemail.final_state == "GREETING"


@pytest.mark.django_db
def test_simulate_call_deterministic_with_seed(local_recordings):
    call_command("simulate_call", lang="uz", outcome="route_andrologist", seed=5)
    call_command("simulate_call", lang="uz", outcome="route_andrologist", seed=5)
    a, b = Call.objects.order_by("pk")
    assert list(a.turns.values_list("text", flat=True)) == list(
        b.turns.values_list("text", flat=True)
    )
