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
