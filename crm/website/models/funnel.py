"""Visits and funnel events (TZ §9, §12, §13). A Visit is one browser session with its
first-touch attribution; events reference it and, once known, the Lead."""

from django.db import models
from django.utils.translation import gettext_lazy as _

from core.choices import Language


class Visit(models.Model):
    session_id = models.CharField(_("session"), max_length=64, unique=True)
    lang = models.CharField(_("language"), max_length=2, choices=Language.choices, blank=True)
    utm_source = models.CharField("utm_source", max_length=200, blank=True)
    utm_medium = models.CharField("utm_medium", max_length=200, blank=True)
    utm_campaign = models.CharField("utm_campaign", max_length=200, blank=True)
    utm_content = models.CharField("utm_content", max_length=200, blank=True)
    utm_term = models.CharField("utm_term", max_length=200, blank=True)
    referrer = models.CharField(_("referrer"), max_length=500, blank=True)
    landing_path = models.CharField(_("landing path"), max_length=300, blank=True)
    first_seen = models.DateTimeField(_("first seen"), auto_now_add=True)
    last_seen = models.DateTimeField(_("last seen"), auto_now=True)
    events_count = models.PositiveIntegerField(_("events"), default=0)

    class Meta:
        verbose_name = _("visit")
        verbose_name_plural = _("visits")
        ordering = ("-first_seen",)

    def __str__(self) -> str:
        return f"{self.session_id[:8]} {self.utm_source or '—'}"

    ATTRIBUTION_FIELDS = (
        "utm_source",
        "utm_medium",
        "utm_campaign",
        "utm_content",
        "utm_term",
        "referrer",
        "landing_path",
    )

    def attribution(self) -> dict[str, str]:
        return {f: getattr(self, f) for f in self.ATTRIBUTION_FIELDS}


class EventName(models.TextChoices):
    """What the browser reports (TZ §9). Absences such as "finished the test but left no
    phone" are derived in admin from TestSubmission / Lead / Order, not sent."""

    PAGE_VIEW = "page_view", _("Page view")
    VIEWED_PRODUCT = "viewed_product", _("Viewed product")
    TEST_STARTED = "test_started", _("Test started")
    TEST_ABANDONED = "test_abandoned", _("Test abandoned")
    TEST_FINISHED = "test_finished", _("Test finished")
    CHECKOUT_STARTED = "checkout_started", _("Checkout started")
    CHECKOUT_ABANDONED = "checkout_abandoned", _("Checkout abandoned")
    ORDER_PLACED = "order_placed", _("Order placed")
    CALLBACK_REQUESTED = "callback_requested", _("Callback requested")


class FunnelEvent(models.Model):
    visit = models.ForeignKey(
        Visit, verbose_name=_("visit"), on_delete=models.CASCADE, related_name="events"
    )
    lead = models.ForeignKey(
        "leads.Lead",
        verbose_name=_("lead"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="funnel_events",
    )
    event = models.CharField(_("event"), max_length=24, choices=EventName.choices, db_index=True)
    path = models.CharField(_("path"), max_length=300, blank=True)
    lang = models.CharField(_("language"), max_length=2, choices=Language.choices, blank=True)
    ts = models.DateTimeField(_("timestamp"))
    created_at = models.DateTimeField(_("received at"), auto_now_add=True)

    class Meta:
        verbose_name = _("funnel event")
        verbose_name_plural = _("funnel events")
        ordering = ("-ts",)
        # the funnel report (website/analytics.py): each visit's last page view, and the
        # events of a period by name
        indexes = [
            models.Index(fields=["visit", "ts"], name="website_fe_visit_ts_idx"),
            models.Index(fields=["event", "ts"], name="website_fe_event_ts_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.event} {self.path}"
