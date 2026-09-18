"""Enumerations shared by several apps. Values are the wire format of the API and the
values stored in the database; labels are what the admin shows (translated)."""

from django.db import models
from django.utils.translation import gettext_lazy as _


class Language(models.TextChoices):
    UZ = "uz", _("Uzbek")
    RU = "ru", _("Russian")


class CallOutcome(models.TextChoices):
    """CLAUDE.md section 10 — exactly these values."""

    ROUTE_ANDROLOGIST = "route_andrologist", _("Route to andrologist")
    ROUTE_REPRODUCTOLOGIST = "route_reproductologist", _("Route to reproductologist")
    RECOMMEND_PRODUCT = "recommend_product", _("Recommend product")
    ROUTE_DOCTOR_AND_PRODUCT = "route_doctor_and_product", _("Doctor and product")
    ESCALATE_HUMAN = "escalate_human", _("Escalate to human")
    ESCALATE_QA = "escalate_qa", _("Escalate: unanswered question")
    NO_ANSWER = "no_answer", _("No answer")
    VOICEMAIL = "voicemail", _("Voicemail")


ESCALATING_OUTCOMES = frozenset({CallOutcome.ESCALATE_HUMAN, CallOutcome.ESCALATE_QA})


class DialogueState(models.TextChoices):
    """CLAUDE.md section 6 state machine."""

    GREETING = "GREETING", "GREETING"
    LISTEN = "LISTEN", "LISTEN"
    INTAKE = "INTAKE", "INTAKE"
    RULES = "RULES", "RULES"
    QA = "QA", "QA"
    CLOSE = "CLOSE", "CLOSE"


class Intent(models.TextChoices):
    """CLAUDE.md section 8 intent classes."""

    INTAKE_ANSWER = "intake_answer", "intake_answer"
    PRODUCT_QUESTION = "product_question", "product_question"
    OFF_TOPIC = "off_topic", "off_topic"
    SMALL_TALK = "small_talk", "small_talk"
    REQUEST_HUMAN = "request_human", "request_human"
    GOODBYE = "goodbye", "goodbye"


class Speaker(models.TextChoices):
    CALLER = "caller", _("Caller")
    AGENT = "agent", _("Agent")
