"""Call, Turn, OutboundTask — CLAUDE.md section 10."""

from django.db import models
from django.utils.translation import gettext_lazy as _

from core.choices import CallOutcome, DialogueState, Intent, Language, Speaker
from core.models import phone_validator


class CallDirection(models.TextChoices):
    INBOUND = "inbound", _("Inbound")
    OUTBOUND = "outbound", _("Outbound")


class Call(models.Model):
    lead = models.ForeignKey(
        "leads.Lead",
        verbose_name=_("lead"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="calls",
    )
    direction = models.CharField(_("direction"), max_length=8, choices=CallDirection.choices)
    from_number = models.CharField(_("from number"), max_length=20, validators=[phone_validator])
    to_number = models.CharField(_("to number"), max_length=20, validators=[phone_validator])
    started_at = models.DateTimeField(_("started at"), db_index=True)
    ended_at = models.DateTimeField(_("ended at"), null=True, blank=True)
    duration_s = models.PositiveIntegerField(_("duration (s)"), null=True, blank=True)
    recording_url = models.CharField(_("recording"), max_length=512, blank=True)
    language_detected = models.CharField(
        _("language detected"), max_length=2, choices=Language.choices, blank=True
    )
    final_state = models.CharField(
        _("final state"), max_length=16, choices=DialogueState.choices, blank=True
    )
    outcome = models.CharField(
        _("outcome"), max_length=32, choices=CallOutcome.choices, blank=True, db_index=True
    )
    intake_json = models.JSONField(_("intake"), default=dict, blank=True)
    needs_review = models.BooleanField(_("needs review"), default=False, db_index=True)

    class Meta:
        verbose_name = _("call")
        verbose_name_plural = _("calls")
        ordering = ("-started_at",)

    def __str__(self) -> str:
        return f"#{self.pk} {self.from_number} → {self.to_number}"

    @property
    def finished(self) -> bool:
        return self.ended_at is not None

    @property
    def caller_number(self) -> str:
        return self.from_number if self.direction == CallDirection.INBOUND else self.to_number


class Turn(models.Model):
    call = models.ForeignKey(
        Call, verbose_name=_("call"), on_delete=models.CASCADE, related_name="turns"
    )
    idx = models.PositiveIntegerField(_("index"))
    speaker = models.CharField(_("speaker"), max_length=8, choices=Speaker.choices)
    text = models.TextField(_("text"))
    lang = models.CharField(_("language"), max_length=2, choices=Language.choices)
    intent = models.CharField(_("intent"), max_length=20, choices=Intent.choices, blank=True)
    state = models.CharField(_("state"), max_length=16, choices=DialogueState.choices)
    kb_entry = models.ForeignKey(
        "kb.KBEntry",
        verbose_name=_("KB entry"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="turns",
    )
    retrieval_score = models.FloatField(_("retrieval score"), null=True, blank=True)
    latency_ms = models.PositiveIntegerField(_("latency (ms)"), null=True, blank=True)
    # Per-stage latencies in ms from the voice pipeline (Phase 2a): caller turns carry
    # vad_end_ms / stt_final_ms, agent turns rules_retrieval_ms / llm_first_token_ms /
    # tts_first_chunk_ms. Empty for text sessions and simulated calls.
    stages_json = models.JSONField(_("stage latencies"), default=dict, blank=True)
    ts = models.DateTimeField(_("timestamp"))

    class Meta:
        verbose_name = _("turn")
        verbose_name_plural = _("turns")
        ordering = ("call", "idx")
        constraints = [models.UniqueConstraint(fields=("call", "idx"), name="turn_unique_idx")]

    def __str__(self) -> str:
        return f"{self.call_id}/{self.idx} {self.speaker}"

    @property
    def stages_display(self) -> str:
        """`vad 210 · stt 640 · rules 55 · llm 900 · tts 180` for the transcript table."""
        labels = {
            "vad_end_ms": "vad",
            "stt_final_ms": "stt",
            "rules_retrieval_ms": "rules",
            "llm_first_token_ms": "llm",
            "tts_first_chunk_ms": "tts",
            "interrupted_after_ms": "interrupted",
        }
        parts = [
            f"{labels[k]} {self.stages_json[k]}" for k in labels if k in (self.stages_json or {})
        ]
        return " · ".join(parts)


class OutboundResult(models.TextChoices):
    ANSWERED = "answered", _("Answered")
    NO_ANSWER = "no_answer", _("No answer")
    BUSY = "busy", _("Busy")
    VOICEMAIL = "voicemail", _("Voicemail")
    FAILED = "failed", _("Failed")


class OutboundTask(models.Model):
    """Phase 4 dialer queue; modelled now so the schema is complete."""

    lead = models.ForeignKey(
        "leads.Lead",
        verbose_name=_("lead"),
        on_delete=models.CASCADE,
        related_name="outbound_tasks",
    )
    scheduled_at = models.DateTimeField(_("scheduled at"), db_index=True)
    attempts = models.PositiveSmallIntegerField(_("attempts"), default=0)
    result = models.CharField(
        _("result"), max_length=16, choices=OutboundResult.choices, blank=True
    )

    class Meta:
        verbose_name = _("outbound task")
        verbose_name_plural = _("outbound tasks")
        ordering = ("scheduled_at",)

    def __str__(self) -> str:
        return f"{self.lead} @ {self.scheduled_at:%Y-%m-%d %H:%M}"
