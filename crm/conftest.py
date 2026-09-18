"""Shared fixtures for the CRM test suite (pytest-django)."""

from __future__ import annotations

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client
from django.utils import timezone

from calls.models import Call, CallDirection
from core.models import ServiceToken
from core.roles import ADMIN_GROUP, CONSULTANT_GROUP, ensure_roles
from kb.seed import seed_kb_entries

User = get_user_model()


@pytest.fixture(autouse=True)
def local_recordings(settings, tmp_path):
    """Every test writes recordings to a temp folder; MinIO is never touched."""
    settings.MINIO_ENDPOINT = ""
    settings.RECORDINGS_LOCAL_DIR = tmp_path / "recordings"
    settings.CELERY_TASK_ALWAYS_EAGER = True
    return settings.RECORDINGS_LOCAL_DIR


@pytest.fixture
def roles(db):
    ensure_roles()
    return {name: Group.objects.get(name=name) for name in (ADMIN_GROUP, CONSULTANT_GROUP)}


@pytest.fixture
def admin_user(roles):
    # No password: tests use force_login, so the account gets an unusable password.
    user = User.objects.create_user("admin", is_staff=True, is_superuser=True)
    user.groups.add(roles[ADMIN_GROUP])
    return user


@pytest.fixture
def consultant_user(roles):
    user = User.objects.create_user("consultant", is_staff=True)
    user.groups.add(roles[CONSULTANT_GROUP])
    return user


@pytest.fixture
def admin_client(admin_user):
    client = Client()
    client.force_login(admin_user)
    return client


@pytest.fixture
def consultant_client(consultant_user):
    client = Client()
    client.force_login(consultant_user)
    return client


@pytest.fixture
def service_token(db) -> str:
    _token, raw = ServiceToken.issue("test-worker")
    return raw


@pytest.fixture
def api_client(service_token) -> Client:
    """Django test client pre-configured with the bearer token."""
    return Client(headers={"Authorization": f"Bearer {service_token}"})


@pytest.fixture
def kb_entries(db):
    seed_kb_entries()
    from kb.models import KBEntry

    return {e.number: e for e in KBEntry.objects.all()}


@pytest.fixture
def call(db) -> Call:
    return Call.objects.create(
        direction=CallDirection.INBOUND,
        from_number="+998901234567",
        to_number="+998712000000",
        started_at=timezone.now(),
    )
