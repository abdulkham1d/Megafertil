from __future__ import annotations

import pytest
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError

from core.models import ServiceToken, hash_token, phone_validator
from core.roles import ADMIN_GROUP, CONSULTANT_GROUP, CONSULTANT_PERMISSIONS


@pytest.mark.django_db
def test_issue_and_authenticate_token():
    token, raw = ServiceToken.issue("worker")
    assert token.key_hash == hash_token(raw) and raw not in token.key_hash
    assert ServiceToken.authenticate(raw) == token
    token.refresh_from_db()
    assert token.last_used_at is not None


@pytest.mark.django_db
def test_inactive_or_wrong_token_rejected():
    token, raw = ServiceToken.issue("worker")
    assert ServiceToken.authenticate("nope") is None
    token.active = False
    token.save()
    assert ServiceToken.authenticate(raw) is None


@pytest.mark.parametrize("value", ["+998901234567", "998901234567", "+12025550123"])
def test_phone_validator_accepts(value):
    phone_validator(value)


@pytest.mark.parametrize("value", ["", "abc", "+998 90 123", "12345678", "+" + "1" * 16])
def test_phone_validator_rejects(value):
    with pytest.raises(ValidationError):
        phone_validator(value)


@pytest.mark.django_db
def test_roles_created_on_migrate(roles):
    admin = roles[ADMIN_GROUP]
    consultant = roles[CONSULTANT_GROUP]
    assert admin.permissions.count() == Permission.objects.count()
    labels = {f"{p.content_type.app_label}.{p.codename}" for p in consultant.permissions.all()}
    assert labels == set(CONSULTANT_PERMISSIONS)
    assert "kb.approve_kbentry" not in labels
    assert not any(label.startswith("auth.") for label in labels)


@pytest.mark.django_db
def test_consultant_user_permissions(consultant_user):
    assert consultant_user.has_perm("escalations.change_escalation")
    assert consultant_user.has_perm("kb.view_kbentry")
    assert not consultant_user.has_perm("kb.approve_kbentry")
    assert not consultant_user.has_perm("kb.change_kbentry")
    assert not consultant_user.has_perm("auth.change_user")
    assert not consultant_user.has_perm("core.view_servicetoken")
