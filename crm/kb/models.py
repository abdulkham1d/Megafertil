"""KBEntry — CLAUDE.md sections 9 and 10.

The embedding column (pgvector) is added in Phase 1 together with ingestion. The review
actions (Phase 3b-1 CRM UI) live on the model so that the admin actions and the UI API
record the same audit trail (`KBReviewEvent`).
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


class UzStatus(models.TextChoices):
    """State of the Uzbek text of an entry (Phase 2a). Only `approved` entries may be
    spoken on the Uzbek path; ingest never touches it (no machine translation)."""

    MISSING = "missing", _("missing")
    DRAFT = "draft", _("draft")
    APPROVED = "approved", _("approved")


class ReviewAction(models.TextChoices):
    """What a reviewer did to an entry (audit trail shown on the entry page)."""

    SAVE_UZ_DRAFT = "save_uz_draft", _("Uzbek draft saved")
    APPROVE_UZ = "approve_uz", _("Uzbek text approved")
    APPROVE_RU = "approve_ru", _("Russian text approved")
    CLEAR_NEEDS_REVIEW = "clear_needs_review", _("Review flag cleared")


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
    # Why the entry was flagged (set on ingest for the CLAUDE.md §9 list, editable in
    # admin); shown to the reviewer next to the flag.
    review_note = models.TextField(_("review note"), blank=True)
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
    uz_status = models.CharField(
        _("Uzbek status"),
        max_length=8,
        choices=UzStatus.choices,
        default=UzStatus.MISSING,
        db_index=True,
    )
    uz_approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Uzbek approved by"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="uz_approved_kb_entries",
    )
    uz_approved_at = models.DateTimeField(_("Uzbek approved at"), null=True, blank=True)

    class Meta:
        verbose_name = _("KB entry")
        verbose_name_plural = _("KB entries")
        ordering = ("number",)
        permissions = [
            ("approve_kbentry", "Can approve KB entries"),
            ("approve_uz_kbentry", "Can approve the Uzbek text of KB entries"),
            ("draft_uz_kbentry", "Can edit the Uzbek draft of KB entries"),
        ]

    def __str__(self) -> str:
        return f"Q{self.number}"

    @property
    def speakable(self) -> bool:
        """Rule 7: entries flagged needs_review are never spoken until approved."""
        return self.active and not self.needs_review

    @property
    def approved(self) -> bool:
        """Client sign-off on the Russian text (independent of the review flag)."""
        return self.approved_at is not None

    def speakable_in(self, lang: str) -> bool:
        """Speakable in one language: Russian needs the entry approved; Uzbek additionally
        needs an approved Uzbek text (rule 11 — never a draft, never a machine
        translation)."""
        if not self.speakable:
            return False
        if lang == "uz":
            return self.uz_status == UzStatus.APPROVED and bool(self.answer_uz)
        return bool(self.answer_ru)

    def _record(self, action: str, user) -> None:
        KBReviewEvent.objects.create(entry=self, action=action, user=user)

    def approve(self, user) -> None:
        """Client sign-off on the Russian text; resolves the review flag as well."""
        self.needs_review = False
        self.approved_by = user
        self.approved_at = timezone.now()
        self.save(update_fields=["needs_review", "approved_by", "approved_at"])
        self._record(ReviewAction.APPROVE_RU, user)

    def clear_needs_review(self, user) -> None:
        """Take the entry off the review list without the formal sign-off."""
        self.needs_review = False
        self.save(update_fields=["needs_review"])
        self._record(ReviewAction.CLEAR_NEEDS_REVIEW, user)

    def save_uz_draft(self, user, question_uz: str, answer_uz: str) -> None:
        """Store the Uzbek text as a draft. Approval is void once the text changes; an
        entry emptied on both sides goes back to `missing`."""
        self.question_uz = question_uz.strip()
        self.answer_uz = answer_uz.strip()
        if self.question_uz or self.answer_uz:
            self.uz_status = UzStatus.DRAFT
        else:
            self.uz_status = UzStatus.MISSING
        self.uz_approved_by = None
        self.uz_approved_at = None
        self.save(
            update_fields=[
                "question_uz",
                "answer_uz",
                "uz_status",
                "uz_approved_by",
                "uz_approved_at",
            ]
        )
        self._record(ReviewAction.SAVE_UZ_DRAFT, user)

    def approve_uz(self, user) -> bool:
        """Mark the Uzbek text approved. Refuses an entry without Uzbek text."""
        if not (self.question_uz.strip() and self.answer_uz.strip()):
            return False
        self.uz_status = UzStatus.APPROVED
        self.uz_approved_by = user
        self.uz_approved_at = timezone.now()
        self.save(update_fields=["uz_status", "uz_approved_by", "uz_approved_at"])
        self._record(ReviewAction.APPROVE_UZ, user)
        return True


class KBReviewEvent(models.Model):
    """Who did what to an entry and when — one row per review action."""

    entry = models.ForeignKey(
        KBEntry, verbose_name=_("KB entry"), on_delete=models.CASCADE, related_name="review_events"
    )
    action = models.CharField(_("action"), max_length=20, choices=ReviewAction.choices)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("user"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="kb_review_events",
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = _("KB review event")
        verbose_name_plural = _("KB review events")
        ordering = ("-created_at", "-id")

    def __str__(self) -> str:
        return f"{self.entry} {self.action} {self.user_id} {self.created_at:%Y-%m-%d %H:%M}"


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
