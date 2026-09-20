"""Lead — CLAUDE.md section 10, extended for the website (Phase 3b-2a, TZ §10):
region, sex, age, traffic attribution and the TZ status pipeline."""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.choices import Language
from core.models import phone_validator


class LeadSource(models.TextChoices):
    LANDING = "landing", _("Landing page")
    INBOUND = "inbound", _("Inbound call")
    OUTBOUND_LIST = "outbound_list", _("Outbound list")


class LeadStatus(models.TextChoices):
    """TZ §10 pipeline. `closed` is kept as a terminal state outside the pipeline
    (a lead that will not buy). Status only moves forward — see `advance_status`."""

    NEW = "new", _("New")
    TEST_DONE = "test_done", _("Test done")
    QUALIFIED = "qualified", _("Qualified")
    MANAGER_CONTACTED = "manager_contacted", _("Manager contacted")
    ORDER_PLACED = "order_placed", _("Order placed")
    PAID = "paid", _("Paid")
    DELIVERED = "delivered", _("Delivered")
    REPEAT = "repeat", _("Repeat purchase")
    CLOSED = "closed", _("Closed")


STATUS_RANK: dict[str, int] = {
    LeadStatus.NEW: 0,
    LeadStatus.TEST_DONE: 1,
    LeadStatus.QUALIFIED: 2,
    LeadStatus.MANAGER_CONTACTED: 3,
    LeadStatus.ORDER_PLACED: 4,
    LeadStatus.PAID: 5,
    LeadStatus.DELIVERED: 6,
    LeadStatus.REPEAT: 7,
}


class Sex(models.TextChoices):
    FEMALE = "female", _("Female")
    MALE = "male", _("Male")


class Lead(models.Model):
    name = models.CharField(_("name"), max_length=120, blank=True)
    phone = models.CharField(_("phone"), max_length=20, validators=[phone_validator], db_index=True)
    source = models.CharField(_("source"), max_length=20, choices=LeadSource.choices)
    language = models.CharField(_("language"), max_length=2, choices=Language.choices)
    status = models.CharField(
        _("status"), max_length=20, choices=LeadStatus.choices, default=LeadStatus.NEW
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("assigned to"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="leads",
    )
    # TZ §10 profile fields (website leads)
    region = models.CharField(_("region"), max_length=40, blank=True)
    district = models.CharField(_("district"), max_length=120, blank=True)
    sex = models.CharField(_("sex"), max_length=6, choices=Sex.choices, blank=True)
    age = models.PositiveSmallIntegerField(_("age"), null=True, blank=True)
    interest = models.CharField(_("interest"), max_length=60, blank=True)
    # TZ §12 attribution, copied from the first-touch Visit when the lead is created
    session_id = models.CharField(_("session"), max_length=64, blank=True, db_index=True)
    utm_source = models.CharField("utm_source", max_length=200, blank=True)
    utm_medium = models.CharField("utm_medium", max_length=200, blank=True)
    utm_campaign = models.CharField("utm_campaign", max_length=200, blank=True)
    utm_content = models.CharField("utm_content", max_length=200, blank=True)
    utm_term = models.CharField("utm_term", max_length=200, blank=True)
    referrer = models.CharField(_("referrer"), max_length=500, blank=True)
    landing_path = models.CharField(_("landing path"), max_length=300, blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("lead")
        verbose_name_plural = _("leads")
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"{self.name or '—'} {self.phone}"

    def advance_status(self, status: str) -> bool:
        """Move the pipeline forward only; `closed` never advances and is never left
        by the website. Returns True when the status changed."""
        if self.status == LeadStatus.CLOSED or status == LeadStatus.CLOSED:
            return False
        if STATUS_RANK.get(status, -1) <= STATUS_RANK.get(self.status, -1):
            return False
        self.status = status
        self.save(update_fields=["status", "updated_at"])
        return True
