from __future__ import annotations

import io

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError

from core.models import ServiceToken
from core.tasks import ping

User = get_user_model()


@pytest.mark.django_db
def test_create_service_token_prints_secret_once():
    out = io.StringIO()
    call_command("create_service_token", name="worker", stdout=out)
    line = out.getvalue().splitlines()[0]
    raw = line.split(": ", 1)[1]
    assert ServiceToken.authenticate(raw) is not None
    with pytest.raises(CommandError):
        call_command("create_service_token", name="worker")


@pytest.mark.django_db
def test_create_demo_users(monkeypatch):
    monkeypatch.setenv("DEMO_ADMIN_PASSWORD", "admin-pass-123")
    monkeypatch.setenv("DEMO_CONSULTANT_PASSWORD", "cons-pass-123")
    call_command("create_demo_users")
    call_command("create_demo_users")  # idempotent
    admin = User.objects.get(username="admin")
    consultant = User.objects.get(username="consultant")
    assert admin.is_superuser and admin.check_password("admin-pass-123")
    assert not consultant.is_superuser and consultant.is_staff
    assert consultant.groups.filter(name="consultant").exists()
    assert consultant.has_perm("escalations.change_escalation")
    assert not consultant.has_perm("kb.approve_kbentry")


@pytest.mark.django_db
def test_create_demo_users_requires_passwords(monkeypatch):
    monkeypatch.delenv("DEMO_ADMIN_PASSWORD", raising=False)
    with pytest.raises(CommandError):
        call_command("create_demo_users")


def test_compile_translations_command(settings):
    out = io.StringIO()
    call_command("compile_translations", stdout=out)
    assert "django.mo" in out.getvalue()
    assert (settings.LOCALE_PATHS[0] / "ru" / "LC_MESSAGES" / "django.mo").exists()


def test_ensure_bucket_without_minio(local_recordings):
    out = io.StringIO()
    call_command("ensure_bucket", stdout=out)
    assert "MinIO not configured" in out.getvalue()


def test_celery_ping_eager(settings):
    assert ping.delay().get() == "pong"
