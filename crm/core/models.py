"""Shared validators for the CRM apps."""

from __future__ import annotations

from django.core.validators import RegexValidator
from django.utils.translation import gettext_lazy as _

# E.164-ish: optional +, 9-15 digits. Uzbek numbers are +998XXXXXXXXX.
phone_validator = RegexValidator(
    regex=r"^\+?\d{9,15}$",
    message=_("Enter a phone number as digits with an optional leading +, e.g. +998901234567."),
)
