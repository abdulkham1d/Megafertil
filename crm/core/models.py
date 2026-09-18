"""Service tokens for the internal API (the agent worker, later the landing backend).

Only a SHA-256 hash is stored. The raw token is printed once by
`manage.py create_service_token` and lives in the worker's environment.
"""

from __future__ import annotations

import hashlib
import secrets

from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

# E.164-ish: optional +, 9-15 digits. Uzbek numbers are +998XXXXXXXXX.
phone_validator = RegexValidator(
    regex=r"^\+?\d{9,15}$",
    message=_("Enter a phone number as digits with an optional leading +, e.g. +998901234567."),
)


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class ServiceToken(models.Model):
    name = models.CharField(_("name"), max_length=64, unique=True)
    key_hash = models.CharField(max_length=64, unique=True, editable=False)
    active = models.BooleanField(_("active"), default=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    last_used_at = models.DateTimeField(_("last used at"), null=True, blank=True)

    class Meta:
        verbose_name = _("service token")
        verbose_name_plural = _("service tokens")

    def __str__(self) -> str:
        return self.name

    @classmethod
    def issue(cls, name: str) -> tuple[ServiceToken, str]:
        """Create a token and return (instance, raw secret). The secret is never stored."""
        raw = secrets.token_urlsafe(32)
        token = cls.objects.create(name=name, key_hash=hash_token(raw))
        return token, raw

    @classmethod
    def authenticate(cls, raw: str) -> ServiceToken | None:
        token = cls.objects.filter(key_hash=hash_token(raw), active=True).first()
        if token is None:
            return None
        cls.objects.filter(pk=token.pk).update(last_used_at=timezone.now())
        return token
