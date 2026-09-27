"""The free 15-question test (TZ §4). The questions, the mapping of answers to intake
facts and the result texts are DATA (`TestDefinition`, YAML) that the client approves
in admin; the verdict comes from the same routing engine as the voice agent
(`agent/rules`), never from a second scorer (CLAUDE.md rule 1)."""

import hashlib
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from core.choices import Language


class TestDefinition(models.Model):
    __test__ = False  # pytest: not a test class

    version = models.PositiveIntegerField(_("version"), default=1)
    yaml_text = models.TextField(_("definition (YAML)"))
    checksum = models.CharField(_("checksum"), max_length=64, editable=False, blank=True)
    approved = models.BooleanField(_("approved"), default=False)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("approved by"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    approved_at = models.DateTimeField(_("approved at"), null=True, blank=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("test definition")
        verbose_name_plural = _("test definitions")
        ordering = ("-version",)
        permissions = [("approve_testdefinition", "Can approve the free test")]

    def __str__(self) -> str:
        return f"v{self.version} {'approved' if self.approved else 'draft'}"

    def save(self, *args, **kwargs):
        new_checksum = hashlib.sha256(self.yaml_text.encode("utf-8")).hexdigest()
        if new_checksum != self.checksum:
            # any edit voids the approval: the client signs off exactly this text
            self.checksum = new_checksum
            self.approved = False
            self.approved_by = None
            self.approved_at = None
        super().save(*args, **kwargs)

    def approve(self, user) -> None:
        self.approved = True
        self.approved_by = user
        self.approved_at = timezone.now()
        super().save(update_fields=["approved", "approved_by", "approved_at", "updated_at"])

    @classmethod
    def current(cls, *, approved_only: bool = False) -> "TestDefinition | None":
        """The newest row of any state; with `approved_only` the newest APPROVED row, which
        is what the public site serves unless WEBSITE_TEST_PREVIEW is on
        (`website.testing.current_definition`), so a new draft never replaces it."""
        rows = cls.objects.order_by("-version", "-pk")
        if approved_only:
            rows = rows.filter(approved=True)
        return rows.first()


class TestSubmission(models.Model):
    __test__ = False  # pytest: not a test class

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    visit = models.ForeignKey(
        "website.Visit",
        verbose_name=_("visit"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="test_submissions",
    )
    lead = models.ForeignKey(
        "leads.Lead",
        verbose_name=_("lead"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="test_submissions",
    )
    lang = models.CharField(_("language"), max_length=2, choices=Language.choices)
    definition_checksum = models.CharField(_("definition checksum"), max_length=64, blank=True)
    answers = models.JSONField(_("answers"), default=dict, blank=True)
    facts = models.JSONField(_("intake facts"), default=dict, blank=True)
    lifestyle = models.JSONField(_("lifestyle answers"), default=dict, blank=True)
    verdict = models.CharField(_("verdict"), max_length=32, blank=True)
    result_key = models.CharField(_("result"), max_length=32, blank=True)
    kb_numbers = models.JSONField(_("KB entries"), default=list, blank=True)
    wants_contact = models.BooleanField(_("wants contact"), null=True, blank=True)
    started_at = models.DateTimeField(_("started at"), auto_now_add=True)
    finished_at = models.DateTimeField(_("finished at"), null=True, blank=True)
    contact_at = models.DateTimeField(_("contact left at"), null=True, blank=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("test submission")
        verbose_name_plural = _("test submissions")
        ordering = ("-started_at",)

    def __str__(self) -> str:
        return f"{str(self.id)[:8]} {self.verdict or 'in progress'}"

    @property
    def finished(self) -> bool:
        return self.finished_at is not None
