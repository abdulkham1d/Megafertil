"""POST /api/leads — create a lead (landing form backend, Phase 3b).
GET /api/leads/call-language — which language agent takes a call with this number."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from django.conf import settings
from django.http import HttpRequest
from ninja import Router, Schema, Status
from pydantic import field_validator

from core.schemas import clean_phone, clean_uz_phone
from leads.models import Lead, LeadSource, LeadStatus

router = Router(tags=["leads"])


class LeadIn(Schema):
    name: str = ""
    phone: str
    source: Literal["landing", "inbound", "outbound_list"] = LeadSource.LANDING
    language: Literal["uz", "ru"]

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str) -> str:
        return clean_phone(v)

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        return v.strip()[:120]


class LeadOut(Schema):
    id: int
    name: str
    phone: str
    source: str
    language: str
    status: str
    created_at: datetime


@router.post("", response={201: LeadOut}, summary="Create a lead")
def create_lead(request: HttpRequest, payload: LeadIn):
    """Always creates a new row; duplicates by phone are visible and merged by hand in
    admin. Status starts as `new`."""
    lead = Lead.objects.create(
        name=payload.name,
        phone=payload.phone,
        source=payload.source,
        language=payload.language,
        status=LeadStatus.NEW,
    )
    return Status(201, lead)


class CallLanguageOut(Schema):
    language: Literal["uz", "ru"]
    source: Literal["lead", "default"]
    lead_id: int | None


@router.get("/call-language", response=CallLanguageOut, summary="Language for a call")
def call_language(request: HttpRequest, phone: str):
    """The call language is set once, before the agent's first word (owner decision
    2026-10-04): the newest lead with this number gives its language (the site language
    the person used when leaving the number); an unknown or unreadable number gets the
    default, Uzbek (AGENT_DEFAULT_LANGUAGE)."""
    default = settings.AGENT_DEFAULT_LANGUAGE
    try:
        number = clean_uz_phone(phone)
    except ValueError:
        number = ""
    lead = Lead.objects.filter(phone=number).order_by("-created_at").first() if number else None
    if lead is not None and lead.language in ("uz", "ru"):
        return {"language": lead.language, "source": "lead", "lead_id": lead.id}
    return {"language": default, "source": "default", "lead_id": None}
