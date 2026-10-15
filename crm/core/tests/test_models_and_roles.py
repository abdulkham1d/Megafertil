from __future__ import annotations

import pytest
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError

from core.models import phone_validator
from core.roles import ADMIN_GROUP, CONSULTANT_GROUP, CONSULTANT_PERMISSIONS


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
    assert consultant_user.has_perm("leads.change_lead")
    assert consultant_user.has_perm("kb.view_kbentry")
    assert not consultant_user.has_perm("kb.approve_kbentry")
    assert not consultant_user.has_perm("kb.change_kbentry")
    assert not consultant_user.has_perm("auth.change_user")
