"""Escalation — CLAUDE.md section 10, plus `assigned_to` / `resolved_at` for the
assign/resolve admin actions (docs/DECISIONS.md 2026-09-18)."""

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from core.models import phone_validator


class EscalationReason(models.TextChoices):
    """Why the agent handed over. Mirrors CLAUDE.md sections 2, 7 and 8."""

    HARD_STOP = "hard_stop", _("Hard-stop condition")
    REQUEST_HUMAN = "request_human", _("Caller asked for a person")
    LOW_CONFIDENCE = "low_confidence", _("Question not covered by the KB")
    OFF_TOPIC_LIMIT = "off_topic_limit", _("Three off-topic turns")
    INTAKE_INCOMPLETE = "intake_incomplete", _("Intake incomplete after ten questions")
    OTHER = "other", _("Other")


class Escalation(models.Model):
    call = models.ForeignKey(
        "calls.Call", verbose_name=_("call"), on_delete=models.CASCADE, related_name="escalations"
    )
    reason = models.CharField(_("reason"), max_length=20, choices=EscalationReason.choices)
    callback_phone = models.CharField(
        _("callback phone"), max_length=20, validators=[phone_validator]
    )
    resolved = models.BooleanField(_("resolved"), default=False, db_index=True)
    notes = models.TextField(_("notes"), blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("assigned to"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="escalations",
    )
    resolved_at = models.DateTimeField(_("resolved at"), null=True, blank=True)

    class Meta:
        verbose_name = _("escalation")
        verbose_name_plural = _("escalations")
        ordering = ("resolved", "-created_at")

    def __str__(self) -> str:
        return f"{self.get_reason_display()} — {self.callback_phone}"

    def resolve(self, user=None) -> None:
        self.resolved = True
        self.resolved_at = timezone.now()
        if user is not None and self.assigned_to_id is None:
            self.assigned_to = user
        self.save(update_fields=["resolved", "resolved_at", "assigned_to"])
