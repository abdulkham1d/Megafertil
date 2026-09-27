"""`/api/public/{test,orders,events,leads}` — the write side of the website: the free
test, orders, funnel events and callback requests. Unauthenticated; every write is
rate-limited per client address, honeypot-checked, and never returns another
person's data (test sessions are UUIDs and answers are never read back)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from django.conf import settings
from django.db import transaction
from django.http import HttpRequest
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Router, Schema, Status
from ninja.errors import HttpError
from pydantic import Field, field_validator

from core.schemas import clean_uz_phone
from leads.models import LeadStatus
from website import testing
from website.models import EventName, TestSubmission
from website.public_content import variant_or_404
from website.regions import REGION_CODES
from website.security import enforce_rate_limit, is_honeypot_filled
from website.services import (
    AttributionIn,
    LeadIn,
    OrderIn,
    get_or_create_visit,
    lead_for_visit,
    link_finished_test,
    notify_manager_async,
    place_order,
    record_events,
    resolve_lead,
)

router = Router(tags=["public-forms"])

Lang = Literal["uz", "ru"]


class AttributionSchema(Schema):
    session_id: str = Field(min_length=8, max_length=64)
    utm_source: str = Field(default="", max_length=200)
    utm_medium: str = Field(default="", max_length=200)
    utm_campaign: str = Field(default="", max_length=200)
    utm_content: str = Field(default="", max_length=200)
    utm_term: str = Field(default="", max_length=200)
    referrer: str = Field(default="", max_length=500)
    landing_path: str = Field(default="", max_length=300)

    def to_attribution(self, lang: str = "") -> AttributionIn:
        return AttributionIn(
            session_id=self.session_id,
            lang=lang,
            utm_source=self.utm_source,
            utm_medium=self.utm_medium,
            utm_campaign=self.utm_campaign,
            utm_content=self.utm_content,
            utm_term=self.utm_term,
            referrer=self.referrer,
            landing_path=self.landing_path,
        )


# ------------------------------------------------------------------ test


class QuestionOut(Schema):
    key: str
    text: str
    help: str
    options: list[dict]
    # [{question, in[]}]: asked only when every condition holds (testing.visible_questions)
    show_if: list[dict]
    # planning option key -> the question worded for that audience; absent key = `text`
    text_by_planning: dict[str, str]


class DefinitionOut(Schema):
    available: bool
    draft: bool
    name: str
    version: int
    questions: list[QuestionOut]


class SessionStartIn(AttributionSchema):
    lang: Lang = "uz"


class SessionOut(Schema):
    id: uuid.UUID
    finished: bool
    answered: list[str]
    result_key: str | None


class AnswersIn(Schema):
    answers: dict[str, str] = Field(max_length=40)


class FinishIn(Schema):
    lang: Lang = "uz"


class ResultOut(Schema):
    result_key: str
    cta: str
    title: str
    paragraphs: list[str]
    no_guarantee: str
    kb: list[int]


class ContactIn(Schema):
    name: str = Field(default="", max_length=120)
    phone: str = Field(default="", max_length=32)
    wants_contact: bool
    website: str = Field(default="", max_length=200)  # honeypot

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        return v.strip()


class OkOut(Schema):
    ok: bool = True


def _available(current: testing.Current) -> bool:
    return current.approved or settings.WEBSITE_TEST_PREVIEW


@router.get("/test/definition", response=DefinitionOut, summary="The free test, per language")
def api_definition(request: HttpRequest, lang: Lang = "uz"):
    current = testing.current_definition()
    available = _available(current)
    return {
        "available": available,
        "draft": not current.approved,
        "name": getattr(current.definition.name, lang),
        "version": current.definition.version,
        "questions": testing.public_questions(current.definition, lang) if available else [],
    }


def _session_out(s: TestSubmission) -> dict:
    return {
        "id": s.id,
        "finished": s.finished,
        "answered": sorted(s.answers.keys()),
        "result_key": s.result_key or None,
    }


@router.post("/test/sessions", response={201: SessionOut}, summary="Start a test session")
def api_start_session(request: HttpRequest, payload: SessionStartIn):
    enforce_rate_limit(request)
    current = testing.current_definition()
    if not _available(current):
        raise HttpError(409, "the test is not available yet")
    visit = get_or_create_visit(payload.to_attribution(payload.lang))
    submission = TestSubmission.objects.create(
        visit=visit, lang=payload.lang, definition_checksum=current.row.checksum
    )
    record_events(
        visit,
        [{"event": EventName.TEST_STARTED, "path": "/test", "lang": payload.lang}],
        lead_for_visit(visit),
    )
    return Status(201, _session_out(submission))


@router.put("/test/sessions/{session_id}/answers", response=SessionOut, summary="Autosave answers")
def api_save_answers(request: HttpRequest, session_id: uuid.UUID, payload: AnswersIn):
    enforce_rate_limit(request, "autosave")
    submission = get_object_or_404(TestSubmission, pk=session_id)
    if submission.finished:
        raise HttpError(409, "the test is already finished")
    # answers to questions hidden by show_if are accepted and kept; finish ignores them
    definition = testing.started_definition(submission.definition_checksum).definition
    cleaned: dict[str, str] = {}
    for key, value in payload.answers.items():
        question = definition.question(key)
        if question is None or not any(o.key == value for o in question.options):
            raise HttpError(422, f"unknown answer {key}={value}")
        cleaned[key] = value
    submission.answers = {**submission.answers, **cleaned}
    submission.save(update_fields=["answers", "updated_at"])
    return _session_out(submission)


@router.post("/test/sessions/{session_id}/finish", response=ResultOut, summary="Compute the result")
def api_finish_session(request: HttpRequest, session_id: uuid.UUID, payload: FinishIn):
    enforce_rate_limit(request)
    submission = get_object_or_404(TestSubmission, pk=session_id)
    definition = testing.started_definition(submission.definition_checksum).definition
    if not submission.finished:
        outcome = testing.evaluate(definition, submission.answers)
        submission.facts = outcome.facts
        submission.lifestyle = outcome.lifestyle
        submission.verdict = outcome.verdict
        submission.result_key = outcome.result_key
        submission.kb_numbers = list(outcome.kb)
        submission.finished_at = timezone.now()
        submission.save(
            update_fields=[
                "facts",
                "lifestyle",
                "verdict",
                "result_key",
                "kb_numbers",
                "finished_at",
                "updated_at",
            ]
        )
        if submission.visit is not None:
            record_events(
                submission.visit,
                [{"event": EventName.TEST_FINISHED, "path": "/test", "lang": payload.lang}],
                submission.lead,
            )
    return testing.result_payload(
        definition, submission.verdict, tuple(submission.kb_numbers), payload.lang
    )


@router.post(
    "/test/sessions/{session_id}/contact", response=OkOut, summary="Ha / Yo'q after the result"
)
def api_contact(request: HttpRequest, session_id: uuid.UUID, payload: ContactIn):
    enforce_rate_limit(request)
    submission = get_object_or_404(TestSubmission, pk=session_id)
    if not submission.finished:
        raise HttpError(409, "finish the test first")
    if is_honeypot_filled(payload.website):
        return {"ok": True}
    if not payload.wants_contact:
        submission.wants_contact = False
        submission.contact_at = timezone.now()
        submission.save(update_fields=["wants_contact", "contact_at", "updated_at"])
        return {"ok": True}
    try:
        phone = clean_uz_phone(payload.phone)
    except ValueError as exc:
        raise HttpError(422, str(exc)) from exc
    with transaction.atomic():
        lead = resolve_lead(
            LeadIn(phone=phone, name=payload.name, lang=submission.lang, visit=submission.visit),
            submission=submission,
        )
        submission.lead = lead
        submission.wants_contact = True
        submission.contact_at = timezone.now()
        submission.save(update_fields=["lead", "wants_contact", "contact_at", "updated_at"])
        lead.advance_status(LeadStatus.TEST_DONE)
        transaction.on_commit(lambda: notify_manager_async("lead", lead.pk))
    return {"ok": True}


# ------------------------------------------------------------------ orders


class OrderPayload(AttributionSchema):
    variant_id: int
    quantity: int = Field(ge=1, le=20)
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(max_length=32)
    region: Literal[REGION_CODES]  # type: ignore[valid-type]
    district: str = Field(default="", max_length=120)
    address: str = Field(default="", max_length=300)
    delivery_method: Literal["courier", "pickup", "post"]
    comment: str = Field(default="", max_length=1000)
    lang: Lang = "uz"
    website: str = Field(default="", max_length=200)  # honeypot

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str) -> str:
        return clean_uz_phone(v)

    @field_validator("name", "district", "address", "comment")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()


class OrderOut(Schema):
    id: uuid.UUID
    amount: int | None
    currency: str


@router.post("/orders", response={201: OrderOut}, summary="Place an order (manager confirms)")
def api_order(request: HttpRequest, payload: OrderPayload):
    enforce_rate_limit(request)
    if is_honeypot_filled(payload.website):
        return Status(201, {"id": uuid.uuid4(), "amount": None, "currency": "UZS"})
    variant = variant_or_404(payload.variant_id)
    visit = get_or_create_visit(payload.to_attribution(payload.lang))
    order = place_order(
        OrderIn(
            variant=variant,
            quantity=payload.quantity,
            name=payload.name,
            phone=payload.phone,
            region=payload.region,
            district=payload.district,
            address=payload.address,
            delivery_method=payload.delivery_method,
            comment=payload.comment,
            lang=payload.lang,
        ),
        visit,
    )
    return Status(
        201,
        {
            "id": order.public_id,
            "amount": int(order.amount) if order.amount is not None else None,
            "currency": order.currency,
        },
    )


# ------------------------------------------------------------------ events


class EventIn(Schema):
    event: Literal[tuple(EventName.values)]  # type: ignore[valid-type]
    path: str = Field(default="", max_length=300)
    lang: Lang | Literal[""] = ""
    ts: datetime | None = None


class EventsIn(AttributionSchema):
    events: list[EventIn] = Field(min_length=1, max_length=20)


# Recorded by the server where they happen (session start, finish, order, callback) with
# the right lead; a browser copy would count them twice, so it is dropped, not rejected
# (an old cached bundle still sends order_placed / callback_requested).
SERVER_EVENTS = frozenset(
    {
        EventName.TEST_STARTED,
        EventName.TEST_FINISHED,
        EventName.ORDER_PLACED,
        EventName.CALLBACK_REQUESTED,
    }
)


@router.post("/events", response={204: None}, summary="Funnel events, batched")
def api_events(request: HttpRequest, payload: EventsIn):
    enforce_rate_limit(request, "autosave")
    visit = get_or_create_visit(payload.to_attribution())
    events = [e.model_dump() for e in payload.events if e.event not in SERVER_EVENTS]
    if events:
        record_events(visit, events, lead_for_visit(visit))
    return Status(204, None)


# ------------------------------------------------------------------ leads (callback)


class CallbackIn(AttributionSchema):
    name: str = Field(default="", max_length=120)
    phone: str = Field(max_length=32)
    lang: Lang = "uz"
    website: str = Field(default="", max_length=200)  # honeypot

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str) -> str:
        return clean_uz_phone(v)


@router.post("/leads", response={201: OkOut}, summary="Callback request")
def api_callback(request: HttpRequest, payload: CallbackIn):
    enforce_rate_limit(request)
    if is_honeypot_filled(payload.website):
        return Status(201, {"ok": True})
    visit = get_or_create_visit(payload.to_attribution(payload.lang))
    with transaction.atomic():
        lead = resolve_lead(
            LeadIn(phone=payload.phone, name=payload.name.strip(), lang=payload.lang, visit=visit)
        )
        # a test finished in this visit without «Ha» still belongs to this person
        link_finished_test(lead, visit)
        record_events(
            visit,
            [
                {
                    "event": EventName.CALLBACK_REQUESTED,
                    "path": "/consultation",
                    "lang": payload.lang,
                }
            ],
            lead,
        )
        transaction.on_commit(lambda: notify_manager_async("lead", lead.pk))
    return Status(201, {"ok": True})
