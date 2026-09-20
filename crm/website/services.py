"""Website domain operations shared by the public API and admin: visits, one-lead-per-
person resolution, orders, and the manager notification hand-off."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime

from django.db import transaction
from django.utils import timezone

from leads.models import Lead, LeadSource, LeadStatus
from website.models import (
    EventName,
    FunnelEvent,
    Order,
    ProductVariant,
    SiteSettings,
    TestSubmission,
    Visit,
)

log = logging.getLogger(__name__)

MAX_EVENTS_PER_VISIT = 500


@dataclass(frozen=True)
class AttributionIn:
    session_id: str
    lang: str = ""
    utm_source: str = ""
    utm_medium: str = ""
    utm_campaign: str = ""
    utm_content: str = ""
    utm_term: str = ""
    referrer: str = ""
    landing_path: str = ""


def get_or_create_visit(attribution: AttributionIn) -> Visit:
    """First touch wins: attribution fields are written once and never overwritten."""
    visit, created = Visit.objects.get_or_create(
        session_id=attribution.session_id,
        defaults={
            "lang": attribution.lang,
            "utm_source": attribution.utm_source,
            "utm_medium": attribution.utm_medium,
            "utm_campaign": attribution.utm_campaign,
            "utm_content": attribution.utm_content,
            "utm_term": attribution.utm_term,
            "referrer": attribution.referrer,
            "landing_path": attribution.landing_path,
        },
    )
    if not created:
        visit.save(update_fields=["last_seen"])
    return visit


@dataclass
class LeadIn:
    phone: str
    name: str = ""
    lang: str = "uz"
    visit: Visit | None = None
    source: str = LeadSource.LANDING
    extra: dict = field(default_factory=dict)


@transaction.atomic
def resolve_lead(data: LeadIn, submission: TestSubmission | None = None) -> Lead:
    """One Lead per person: the test session's lead, else the latest lead with this
    phone, else a new row carrying the visit's attribution (docs/DECISIONS.md)."""
    lead: Lead | None = submission.lead if submission is not None else None
    if lead is None:
        lead = Lead.objects.filter(phone=data.phone).order_by("-created_at").first()
    if lead is None:
        attribution = data.visit.attribution() if data.visit else {}
        lead = Lead.objects.create(
            name=data.name,
            phone=data.phone,
            source=data.source,
            language=data.lang,
            session_id=data.visit.session_id if data.visit else "",
            **attribution,
            **data.extra,
        )
        return lead
    changed: list[str] = []
    if data.name and data.name != lead.name:
        lead.name = data.name
        changed.append("name")
    if not lead.session_id and data.visit:
        lead.session_id = data.visit.session_id
        changed.append("session_id")
    for key, value in data.extra.items():
        if value and not getattr(lead, key):
            setattr(lead, key, value)
            changed.append(key)
    if changed:
        lead.save(update_fields=[*changed, "updated_at"])
    return lead


def record_events(visit: Visit, events: list[dict], lead: Lead | None = None) -> int:
    """Store client events, capped per visit. `ts` falls back to now; the lead is the
    one the server knows for this session, never the client's claim."""
    if visit.events_count >= MAX_EVENTS_PER_VISIT:
        return 0
    room = MAX_EVENTS_PER_VISIT - visit.events_count
    rows = []
    for item in events[:room]:
        ts = item.get("ts") or timezone.now()
        if isinstance(ts, datetime) and timezone.is_naive(ts):
            ts = timezone.make_aware(ts)
        rows.append(
            FunnelEvent(
                visit=visit,
                lead=lead,
                event=item["event"],
                path=(item.get("path") or "")[:300],
                lang=item.get("lang") or "",
                ts=ts,
            )
        )
    FunnelEvent.objects.bulk_create(rows)
    Visit.objects.filter(pk=visit.pk).update(events_count=visit.events_count + len(rows))
    return len(rows)


def lead_for_visit(visit: Visit | None) -> Lead | None:
    if visit is None:
        return None
    submission = (
        TestSubmission.objects.filter(visit=visit, lead__isnull=False)
        .order_by("-started_at")
        .first()
    )
    if submission is not None:
        return submission.lead
    return Lead.objects.filter(session_id=visit.session_id).order_by("-created_at").first()


@dataclass(frozen=True)
class OrderIn:
    variant: ProductVariant
    quantity: int
    name: str
    phone: str
    region: str
    district: str
    address: str
    delivery_method: str
    comment: str
    lang: str


@transaction.atomic
def place_order(data: OrderIn, visit: Visit | None) -> Order:
    """Order + lead (status forward to order_placed, or repeat when the phone already
    ordered), prices snapshotted from the variant, then the manager is notified."""
    previous_orders = Order.objects.filter(phone=data.phone).exists()
    lead = resolve_lead(
        LeadIn(
            phone=data.phone,
            name=data.name,
            lang=data.lang,
            visit=visit,
            extra={"region": data.region, "district": data.district, "interest": data.variant.sku},
        )
    )
    unit_price = data.variant.price
    amount = unit_price * data.quantity if unit_price is not None else None
    order = Order.objects.create(
        lead=lead,
        visit=visit,
        variant=data.variant,
        quantity=data.quantity,
        unit_price=unit_price,
        amount=amount,
        currency=SiteSettings.load().currency,
        name=data.name,
        phone=data.phone,
        region=data.region,
        district=data.district,
        address=data.address,
        delivery_method=data.delivery_method,
        comment=data.comment,
        lang=data.lang,
    )
    lead.advance_status(LeadStatus.REPEAT if previous_orders else LeadStatus.ORDER_PLACED)
    if visit is not None:
        record_events(
            visit, [{"event": EventName.ORDER_PLACED, "path": "/order", "lang": data.lang}], lead
        )
    transaction.on_commit(lambda: notify_manager_async("order", order.pk))
    return order


def notify_manager_async(kind: str, pk: int) -> None:
    from website.tasks import notify_manager

    try:
        notify_manager.delay(kind, pk)
    except Exception as exc:  # broker down: the CRM row exists, the notification is lost
        log.warning("notify_manager(%s, %s) could not be queued: %s", kind, pk, exc)
