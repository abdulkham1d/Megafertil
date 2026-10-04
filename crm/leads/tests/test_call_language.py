"""GET /api/leads/call-language: the call language comes from the CRM, Uzbek by default
(owner decision 2026-10-04)."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from leads.models import Lead

URL = "/api/leads/call-language"
pytestmark = pytest.mark.django_db


def lang(client: Client, phone: str) -> dict:
    r = client.get(URL, {"phone": phone})
    assert r.status_code == 200, r.content
    return r.json()


def test_a_lead_from_the_russian_site_gets_russian(api_client):
    lead = Lead.objects.create(phone="+998901234567", source="landing", language="ru")
    assert lang(api_client, "+998 (90) 123-45-67") == {
        "language": "ru",
        "source": "lead",
        "lead_id": lead.id,
    }


def test_a_lead_from_the_uzbek_site_gets_uzbek(api_client):
    Lead.objects.create(phone="+998901234567", source="landing", language="uz")
    assert lang(api_client, "901234567")["language"] == "uz"


def test_an_unknown_or_unreadable_number_gets_the_default_uzbek(api_client):
    Lead.objects.create(phone="+998901234567", source="landing", language="ru")
    for phone in ("+998935550000", "12", "", "+7 999 000 00 00"):
        assert lang(api_client, phone) == {"language": "uz", "source": "default", "lead_id": None}


def test_the_newest_lead_with_the_number_wins(api_client):
    old = Lead.objects.create(phone="+998901234567", source="landing", language="ru")
    Lead.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=3))
    new = Lead.objects.create(phone="+998901234567", source="landing", language="uz")
    assert lang(api_client, "+998901234567")["lead_id"] == new.id


def test_the_default_comes_from_settings(api_client, settings):
    settings.AGENT_DEFAULT_LANGUAGE = "ru"
    assert lang(api_client, "+998935550000")["language"] == "ru"


def test_needs_the_service_token():
    assert Client().get(URL, {"phone": "+998901234567"}).status_code == 401
