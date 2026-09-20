"""`/api/ui/leads*` — read-only leads for the consultant UI and the website smoke:
the list (newest first, phone / status / source filters) and one lead with its test
submissions and orders. Writes stay in the admin (Phase 3b-2a)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from django.db.models import QuerySet
from django.http import HttpRequest
from django.shortcuts import get_object_or_404
from ninja import Query, Router, Schema
from pydantic import Field

from core.pagination import PageParams, paginate
from core.schemas import clean_uz_phone
from core.ui_auth import require_perm
from leads.models import Lead, LeadSource, LeadStatus
from website.models import Order, TestSubmission

router = Router(tags=["ui-leads"])

PERM_VIEW = "leads.view_lead"

Status = Literal[tuple(LeadStatus.values)]  # type: ignore[valid-type]
Source = Literal[tuple(LeadSource.values)]  # type: ignore[valid-type]


class LeadFilters(Schema):
    phone: str | None = Field(default=None, max_length=32)
    status: Status | None = None  # type: ignore[valid-type]
    source: Source | None = None  # type: ignore[valid-type]
    q: str | None = Field(default=None, max_length=120)


class LeadItem(Schema):
    id: int
    name: str
    phone: str
    source: str
    language: str
    status: str
    region: str
    interest: str
    utm_source: str
    utm_medium: str
    utm_campaign: str
    landing_path: str
    created_at: datetime
    updated_at: datetime


class LeadPage(Schema):
    items: list[LeadItem]
    total: int
    page: int
    page_size: int


class SubmissionOut(Schema):
    id: str
    lang: str
    started_at: datetime
    finished_at: datetime | None
    verdict: str
    result_key: str
    kb_numbers: list[int]
    wants_contact: bool | None
    answers: dict[str, str]
    facts: dict
    lifestyle: dict


class OrderOut(Schema):
    public_id: str
    sku: str
    quantity: int
    amount: int | None
    currency: str
    status: str
    delivery_method: str
    region: str
    created_at: datetime


class LeadDetail(LeadItem):
    district: str
    sex: str
    age: int | None
    referrer: str
    utm_content: str
    utm_term: str
    submissions: list[SubmissionOut]
    orders: list[OrderOut]


def apply_filters(queryset: QuerySet, f: LeadFilters) -> QuerySet:
    if f.phone:
        try:
            queryset = queryset.filter(phone=clean_uz_phone(f.phone))
        except ValueError:
            queryset = queryset.filter(phone__icontains=f.phone)
    if f.status:
        queryset = queryset.filter(status=f.status)
    if f.source:
        queryset = queryset.filter(source=f.source)
    if f.q:
        queryset = queryset.filter(name__icontains=f.q)
    return queryset


def lead_item(lead: Lead) -> dict:
    return {
        "id": lead.pk,
        "name": lead.name,
        "phone": lead.phone,
        "source": lead.source,
        "language": lead.language,
        "status": lead.status,
        "region": lead.region,
        "interest": lead.interest,
        "utm_source": lead.utm_source,
        "utm_medium": lead.utm_medium,
        "utm_campaign": lead.utm_campaign,
        "landing_path": lead.landing_path,
        "created_at": lead.created_at,
        "updated_at": lead.updated_at,
    }


def submission_out(s: TestSubmission) -> dict:
    return {
        "id": str(s.pk),
        "lang": s.lang,
        "started_at": s.started_at,
        "finished_at": s.finished_at,
        "verdict": s.verdict,
        "result_key": s.result_key,
        "kb_numbers": list(s.kb_numbers),
        "wants_contact": s.wants_contact,
        "answers": dict(s.answers),
        "facts": dict(s.facts),
        "lifestyle": dict(s.lifestyle),
    }


def order_out(o: Order) -> dict:
    return {
        "public_id": str(o.public_id),
        "sku": o.variant.sku,
        "quantity": o.quantity,
        "amount": int(o.amount) if o.amount is not None else None,
        "currency": o.currency,
        "status": o.status,
        "delivery_method": o.delivery_method,
        "region": o.region,
        "created_at": o.created_at,
    }


@router.get("", response=LeadPage, summary="Leads, newest first")
def api_leads(request: HttpRequest, filters: Query[LeadFilters], page: Query[PageParams]):
    require_perm(request, PERM_VIEW)
    queryset = apply_filters(Lead.objects.order_by("-created_at", "-id"), filters)
    result = paginate(queryset, page)
    return {**result, "items": [lead_item(lead) for lead in result["items"]]}


@router.get("/{lead_id}", response=LeadDetail, summary="One lead with test submissions and orders")
def api_lead(request: HttpRequest, lead_id: int):
    require_perm(request, PERM_VIEW)
    lead = get_object_or_404(Lead, pk=lead_id)
    submissions = TestSubmission.objects.filter(lead=lead).order_by("-started_at")
    orders = Order.objects.filter(lead=lead).select_related("variant").order_by("-created_at")
    return {
        **lead_item(lead),
        "district": lead.district,
        "sex": lead.sex,
        "age": lead.age,
        "referrer": lead.referrer,
        "utm_content": lead.utm_content,
        "utm_term": lead.utm_term,
        "submissions": [submission_out(s) for s in submissions],
        "orders": [order_out(o) for o in orders],
    }
