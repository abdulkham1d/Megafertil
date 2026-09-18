"""Create a realistic fake call so the CRM admin can be demoed without real audio.

    manage.py simulate_call --lang uz --outcome recommend_product
    manage.py simulate_call --lang ru --outcome escalate_human --phone +998901112233 --seed 7

What it creates
- a Lead for the caller number (source: inbound) if none exists
- a Call (inbound to the project number) with 9–11 turns following the state machine,
  intake_json matching the outcome, duration from the turn timing
- an Escalation when the outcome is escalate_human / escalate_qa
- a short silent WAV stored through the same storage path the API uses (MinIO in
  docker, a local folder on a laptop)
- the seed KB entries (kb/seed.py) if the KB table is empty, so agent turns carry a
  kb_entry_id

no_answer / voicemail produce 0 / 1 turns and no recording, as real ones would.
"""

from __future__ import annotations

import random
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from calls.models import CallDirection, Turn
from calls.services import RecordingUpload, finish_call, start_call
from calls.simulation import (
    build_intake,
    build_transcript,
    escalation_for,
    final_state_for,
    silent_wav,
    turn_timestamps,
)
from core.choices import CallOutcome, Language
from kb.models import KBEntry
from kb.seed import seed_kb_entries
from leads.models import Lead, LeadSource

PROJECT_NUMBER = "+998712000000"  # placeholder until the SIP number exists (CLAUDE.md 13.1)
DEMO_CALLER_NUMBERS = ("+998901234567", "+998935550101", "+998977778899", "+998909998877")


class Command(BaseCommand):
    help = "Create a fake but realistic call (turns, intake, escalation, silent recording)."

    def add_arguments(self, parser):
        parser.add_argument("--lang", required=True, choices=Language.values)
        parser.add_argument("--outcome", required=True, choices=CallOutcome.values)
        parser.add_argument("--phone", help="caller number; default: one of the demo numbers")
        parser.add_argument("--seed", type=int, default=None, help="deterministic variation")
        parser.add_argument(
            "--no-recording", action="store_true", help="skip the silent WAV upload"
        )

    def handle(self, *args, **options):
        lang: str = options["lang"]
        outcome: str = options["outcome"]
        # Seeded PRNG for repeatable demo dialogues; nothing here is security-relevant.
        rng = random.Random(options["seed"])
        phone = options["phone"] or rng.choice(DEMO_CALLER_NUMBERS)

        if not KBEntry.objects.exists():
            created = seed_kb_entries()
            self.stdout.write(f"seeded {created} KB entries")

        lead, lead_created = Lead.objects.get_or_create(
            phone=phone,
            defaults={"source": LeadSource.INBOUND, "language": lang, "name": ""},
        )

        script = build_transcript(lang, outcome, rng)
        answered = outcome != CallOutcome.NO_ANSWER
        started_at = timezone.now() - timedelta(minutes=rng.randint(5, 240))
        stamps = turn_timestamps(started_at, len(script), rng)
        ended_at = (stamps[-1] if stamps else started_at) + timedelta(seconds=rng.uniform(2, 6))
        if not answered:
            ended_at = started_at + timedelta(seconds=25)

        call = start_call(
            direction=CallDirection.INBOUND,
            from_number=phone,
            to_number=PROJECT_NUMBER,
            started_at=started_at,
            lead=lead,
            language_detected=lang if answered else "",
        )

        kb_by_number = {
            e.number: e
            for e in KBEntry.objects.filter(number__in={t.kb_number for t in script if t.kb_number})
        }
        missing = {t.kb_number for t in script if t.kb_number} - set(kb_by_number)
        if missing:
            raise CommandError(f"KB entries missing for the script: {sorted(missing)}")

        Turn.objects.bulk_create(
            Turn(
                call=call,
                idx=idx,
                speaker=t.speaker,
                text=t.text,
                lang=lang,
                intent=t.intent,
                state=t.state,
                kb_entry=kb_by_number.get(t.kb_number) if t.kb_number else None,
                retrieval_score=t.retrieval_score,
                latency_ms=rng.randint(450, 1100) if t.speaker == "agent" else None,
                ts=stamps[idx],
            )
            for idx, t in enumerate(script)
        )

        recording = None
        if answered and not options["no_recording"]:
            recording = RecordingUpload(
                data=silent_wav(seconds=4.0), filename=f"call-{call.pk}.wav"
            )

        finish_call(
            call,
            outcome=outcome,
            final_state=final_state_for(outcome),
            intake=build_intake(outcome),
            ended_at=ended_at,
            language_detected=lang if answered else None,
            escalation=escalation_for(outcome),
            recording=recording,
        )

        self.stdout.write(
            f"call #{call.pk}: {lang} {outcome}, {len(script)} turns, "
            f"{call.duration_s}s, lead {'created' if lead_created else 'reused'} ({phone}), "
            f"recording={'yes' if call.recording_url else 'no'}, "
            f"escalation={'yes' if call.escalations.exists() else 'no'}"
        )
