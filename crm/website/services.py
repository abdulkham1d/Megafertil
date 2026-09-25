"""Website domain operations shared by the public API and admin: visits, one-lead-per-
person resolution (with the utm backfill), linking a finished test to its lead, orders,
and the manager notification hand-off."""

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


UTM_FIELDS = ("utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term")


def _backfill_attribution(lead: Lead, visit: Visit | None) -> list[str]:
    """Copy the visit's attribution onto a lead that has none. Only when all five utm
    fields of the lead are empty and the visit carries at least one utm value; referrer
    and landing path come along when the lead's are empty. Never overwrites a value.
    Returns the changed field names (the caller saves)."""
    if visit is None or any(getattr(lead, f) for f in UTM_FIELDS):
        return []
    if not any(getattr(visit, f) for f in UTM_FIELDS):
        return []
    changed: list[str] = []
    for name in (*UTM_FIELDS, "referrer", "landing_path"):
        value = getattr(visit, name)
        if value and not getattr(lead, name):
            setattr(lead, name, value)
            changed.append(name)
    return changed


@transaction.atomic
def resolve_lead(data: LeadIn, submission: TestSubmission | None = None) -> Lead:
    """One Lead per person: the test session's lead, else the latest lead with this
    phone, else a new row carrying the visit's attribution (docs/DECISIONS.md).

    An existing lead gets the visit's session id when it has none, the new name, the
    `extra` profile fields it is missing, and the visit's utm / referrer / landing path
    when the lead has no utm at all (`_backfill_attribution`). A non-empty value on
    the lead is never overwritten."""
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
    changed.extend(f for f in _backfill_attribution(lead, data.visit) if f not in changed)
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


def link_finished_test(lead: Lead, visit: Visit | None) -> TestSubmission | None:
    """The visitor finished the free test but left the result without «Ha», then sent
    the callback or the order form from the same browser session: link the visit's most
    recent finished test that has no lead yet to this lead and move the lead forward to
    `test_done`. `Lead.advance_status` is forward-only, so a lead already further along
    (or closed) keeps its status; `wants_contact` stays as the visitor left it. A test
    already linked to a lead is never re-linked. Call inside the caller's transaction.
    Returns the linked submission, or None."""
    if visit is None:
        return None
    submission = (
        TestSubmission.objects.filter(visit=visit, lead__isnull=True, finished_at__isnull=False)
        .order_by("-finished_at", "-started_at")
        .first()
    )
    if submission is None:
        return None
    # conditional update: a concurrent request that linked it first wins
    linked = TestSubmission.objects.filter(pk=submission.pk, lead__isnull=True).update(
        lead=lead, updated_at=timezone.now()
    )
    if not linked:
        return None
    submission.lead = lead
    lead.advance_status(LeadStatus.TEST_DONE)
    return submission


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
    ordered), prices snapshotted from the variant, then the manager is notified. A test
    finished in the same visit without «Ha» is linked to the lead first
    (`link_finished_test`)."""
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
    link_finished_test(lead, visit)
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
