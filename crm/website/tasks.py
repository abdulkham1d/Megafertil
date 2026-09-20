"""Manager notifications (TZ §14 "клиент → CRM → уведомление менеджеру"). Channel:
email when EMAIL_HOST + MANAGER_EMAIL are configured, otherwise a log line — the CRM
row is the source of truth either way. Per-phone throttle keeps a bot from flooding
the manager (docs/DECISIONS.md)."""

from __future__ import annotations

import logging

from celery import shared_task
from django.conf import settings
from django.core.cache import cache
from django.core.mail import send_mail
from django.urls import reverse

log = logging.getLogger(__name__)

THROTTLE_SECONDS = 600


def _admin_link(kind: str, pk: int) -> str:
    model = {"order": "website_order", "lead": "leads_lead"}[kind]
    path = reverse(f"admin:{model}_change", args=[pk])
    return f"{settings.PUBLIC_CRM_URL.rstrip('/')}{path}"


def _phone_for(kind: str, pk: int) -> str:
    if kind == "order":
        from website.models import Order

        return Order.objects.filter(pk=pk).values_list("phone", flat=True).first() or ""
    from leads.models import Lead

    return Lead.objects.filter(pk=pk).values_list("phone", flat=True).first() or ""


def throttled(phone: str) -> bool:
    """True when this phone already triggered a notification in the last 10 minutes."""
    if not phone:
        return False
    key = f"website:notify:{phone}"
    if not cache.add(key, "1", THROTTLE_SECONDS):
        return True
    return False


@shared_task(name="website.notify_manager")
def notify_manager(kind: str, pk: int) -> str:
    """Body = the admin link and the id only (no PII in the channel)."""
    phone = _phone_for(kind, pk)
    if throttled(phone):
        log.info("notification throttled for %s %s", kind, pk)
        return "throttled"
    link = _admin_link(kind, pk)
    subject = {"order": "Новый заказ", "lead": "Новая заявка"}[kind] + f" #{pk}"
    body = f"{subject}\n{link}\n"
    if settings.MANAGER_EMAIL and settings.EMAIL_HOST:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [settings.MANAGER_EMAIL])
        return "email"
    log.info("MANAGER NOTIFICATION %s", body.replace("\n", " "))
    return "log"
