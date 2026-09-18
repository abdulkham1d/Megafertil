"""KBEntry — CLAUDE.md sections 9 and 10.

The embedding column (pgvector) is added in Phase 1 together with ingestion.
"""

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from pgvector.django import VectorField


class RiskTier(models.IntegerChoices):
    FACTUAL = 1, _("1 — factual")
    SITUATIONAL = 2, _("2 — situational / emotional")
    CLINICAL = 3, _("3 — clinical claim")


class KBEntry(models.Model):
    number = models.PositiveIntegerField(_("number"), unique=True)
    section = models.CharField(_("section"), max_length=120, blank=True)
    question_ru = models.TextField(_("question (ru)"))
    answer_ru = models.TextField(_("answer (ru)"))
    question_uz = models.TextField(_("question (uz)"), blank=True)
    answer_uz = models.TextField(_("answer (uz)"), blank=True)
    risk_tier = models.PositiveSmallIntegerField(
        _("risk tier"), choices=RiskTier.choices, default=RiskTier.FACTUAL
    )
    needs_review = models.BooleanField(_("needs review"), default=False, db_index=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("approved by"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_kb_entries",
    )
    approved_at = models.DateTimeField(_("approved at"), null=True, blank=True)
    active = models.BooleanField(_("active"), default=True)

    class Meta:
        verbose_name = _("KB entry")
        verbose_name_plural = _("KB entries")
        ordering = ("number",)
        permissions = [("approve_kbentry", "Can approve KB entries")]

    def __str__(self) -> str:
        return f"Q{self.number}"

    @property
    def speakable(self) -> bool:
        """Rule 7: entries flagged needs_review are never spoken until approved."""
        return self.active and not self.needs_review

    def approve(self, user) -> None:
        self.needs_review = False
        self.approved_by = user
        self.approved_at = timezone.now()
        self.save(update_fields=["needs_review", "approved_by", "approved_at"])


class KBEmbedding(models.Model):
    """Embedding of `question_ru` (Phase 1 retrieval indexes questions, not answers).

    The table only exists on PostgreSQL (pgvector); the migration skips SQLite so the
    laptop test suite runs without the extension. One row per entry per language.
    """

    entry = models.ForeignKey(KBEntry, on_delete=models.CASCADE, related_name="embeddings")
    lang = models.CharField(max_length=2, default="ru")
    model_name = models.CharField(max_length=120)
    vector = VectorField(dimensions=1024)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("entry", "lang"), name="kbembedding_unique_entry_lang")
        ]

    def __str__(self) -> str:
        return f"{self.entry} [{self.lang}] {self.model_name}"
