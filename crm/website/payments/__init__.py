"""Payment providers (plan step D4-1). `get_provider()` returns the adapter named by
`settings.PAYMENT_PROVIDER`; only "manual" exists until the owner chooses a provider.
Nothing calls a gateway yet, and the order flow does not use this package."""

from __future__ import annotations

from collections.abc import Callable
from types import MappingProxyType

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from website.payments.base import PaymentError, PaymentEvent, PaymentProvider, PaymentStart
from website.payments.manual import ManualProvider

__all__ = [
    "ManualProvider",
    "PaymentError",
    "PaymentEvent",
    "PaymentProvider",
    "PaymentStart",
    "get_provider",
]

PROVIDERS: MappingProxyType[str, Callable[[], PaymentProvider]] = MappingProxyType(
    {ManualProvider.name: ManualProvider}
)


def get_provider() -> PaymentProvider:
    """An unknown name is a configuration error, never a silent fall back to manual."""
    name = str(settings.PAYMENT_PROVIDER).strip().lower()
    factory = PROVIDERS.get(name)
    if factory is None:
        known = ", ".join(sorted(PROVIDERS))
        raise ImproperlyConfigured(
            f"PAYMENT_PROVIDER={name!r} is not a known payment provider (known: {known})"
        )
    return factory()
