from __future__ import annotations

import json

import pytest
from django.test import Client

from leads.models import Lead

URL = "/api/leads"


def post(client: Client, payload: dict):
    return client.post(URL, data=json.dumps(payload), content_type="application/json")


@pytest.mark.django_db
def test_create_lead(api_client):
    r = post(api_client, {"name": "  Dilnoza ", "phone": "+998 (90) 123-45-67", "language": "uz"})
    assert r.status_code == 201, r.content
    body = r.json()
    assert body["phone"] == "+998901234567" and body["name"] == "Dilnoza"
    assert body["source"] == "landing" and body["status"] == "new"
    assert Lead.objects.count() == 1


@pytest.mark.django_db
def test_create_lead_validation(api_client):
    assert post(api_client, {"phone": "12", "language": "uz"}).status_code == 422
    assert post(api_client, {"phone": "+998901234567", "language": "en"}).status_code == 422


@pytest.mark.django_db
def test_create_lead_requires_token():
    assert post(Client(), {"phone": "+998901234567", "language": "ru"}).status_code == 401


@pytest.mark.django_db
def test_lead_str():
    lead = Lead.objects.create(phone="+998901234567", source="inbound", language="ru")
    assert str(lead) == "— +998901234567"
