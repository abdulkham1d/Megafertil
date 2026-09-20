"""Shared validators for API schemas."""

from __future__ import annotations

import re

_PHONE_RE = re.compile(r"^\+?\d{9,15}$")


def clean_phone(value: str) -> str:
    """Strip spaces/dashes/parentheses, then require +? and 9-15 digits."""
    compact = re.sub(r"[\s\-()]", "", value or "")
    if not _PHONE_RE.match(compact):
        raise ValueError("phone must be digits with an optional leading +, e.g. +998901234567")
    return compact


def clean_uz_phone(value: str) -> str:
    """Website forms: an Uzbek mobile number. Nine digits get the +998 prefix; anything
    that is not +998 followed by nine digits is rejected."""
    compact = re.sub(r"[\s\-()]", "", value or "")
    if re.fullmatch(r"\d{9}", compact):
        compact = "+998" + compact
    elif re.fullmatch(r"998\d{9}", compact):
        compact = "+" + compact
    if not re.fullmatch(r"\+998\d{9}", compact):
        raise ValueError("phone must be an Uzbek number: +998 and nine digits")
    return compact
