"""Lead — CLAUDE.md section 10."""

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
    NEW = "new", _("New")
    IN_PROGRESS = "in_progress", _("In progress")
    CALLBACK = "callback", _("Callback scheduled")
    ORDERED = "ordered", _("Ordered")
    CLOSED = "closed", _("Closed")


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
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        verbose_name = _("lead")
        verbose_name_plural = _("leads")
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"{self.name or '—'} {self.phone}"
