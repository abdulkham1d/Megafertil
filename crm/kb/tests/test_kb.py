from __future__ import annotations

import pytest

from kb.models import KBEntry, RiskTier
from kb.seed import SEED_ENTRIES, seed_kb_entries


@pytest.mark.django_db
def test_seed_is_idempotent_and_never_overwrites():
    assert seed_kb_entries() == len(SEED_ENTRIES)
    entry = KBEntry.objects.get(number=9)
    entry.answer_ru = "edited by the client"
    entry.save()
    assert seed_kb_entries() == 0
    assert KBEntry.objects.get(number=9).answer_ru == "edited by the client"


@pytest.mark.django_db
def test_seed_flags_only_q65_for_review():
    seed_kb_entries()
    assert list(KBEntry.objects.filter(needs_review=True).values_list("number", flat=True)) == [65]
    assert KBEntry.objects.get(number=65).risk_tier == RiskTier.CLINICAL
    assert not KBEntry.objects.get(number=65).speakable
    assert KBEntry.objects.get(number=511).speakable


@pytest.mark.django_db
def test_approve_sets_audit_fields(admin_user):
    seed_kb_entries()
    entry = KBEntry.objects.get(number=65)
    entry.approve(admin_user)
    entry.refresh_from_db()
    assert not entry.needs_review and entry.approved_by == admin_user and entry.approved_at
    assert str(entry) == "Q65"


@pytest.mark.django_db
def test_inactive_entry_is_not_speakable():
    seed_kb_entries()
    entry = KBEntry.objects.get(number=3)
    entry.active = False
    entry.save()
    assert not entry.speakable
