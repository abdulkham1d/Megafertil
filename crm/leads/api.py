"""POST /api/leads — create a lead (landing form backend, Phase 3b)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from django.http import HttpRequest
from ninja import Router, Schema, Status
from pydantic import field_validator

from core.schemas import clean_phone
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
