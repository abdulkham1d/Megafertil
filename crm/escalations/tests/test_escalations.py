from __future__ import annotations

import pytest

from escalations.models import Escalation, EscalationReason


@pytest.mark.django_db
def test_resolve_assigns_when_unassigned(call, consultant_user):
    esc = Escalation.objects.create(
        call=call, reason=EscalationReason.REQUEST_HUMAN, callback_phone="+998901234567"
    )
    esc.resolve(consultant_user)
    esc.refresh_from_db()
    assert esc.resolved and esc.resolved_at and esc.assigned_to == consultant_user


@pytest.mark.django_db
def test_resolve_keeps_existing_assignee(call, consultant_user, admin_user):
    esc = Escalation.objects.create(
        call=call,
        reason=EscalationReason.LOW_CONFIDENCE,
        callback_phone="+998901234567",
        assigned_to=consultant_user,
    )
    esc.resolve(admin_user)
    esc.refresh_from_db()
    assert esc.assigned_to == consultant_user
    assert "+998901234567" in str(esc)


@pytest.mark.django_db
def test_default_ordering_open_first(call):
    done = Escalation.objects.create(
        call=call, reason=EscalationReason.OTHER, callback_phone="+998901234567", resolved=True
    )
    open_ = Escalation.objects.create(
        call=call, reason=EscalationReason.OTHER, callback_phone="+998901234567"
    )
    assert list(Escalation.objects.all()) == [open_, done]
