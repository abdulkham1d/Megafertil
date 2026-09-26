"""Payment provider interface (TZ §14, plan step D4-1). An adapter only: the provider
(Payme / Click / Uzum) is not chosen, so the manual provider is the one implementation.
A real adapter needs the owner's provider choice, merchant credentials, a callback
domain and a DECISIONS entry for payment data leaving the country (rule 12)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:  # the interface stays importable before the app registry is ready
    from django.http import HttpRequest

    from website.models import Order, OrderStatus


class PaymentError(Exception):
    """A provider could not start a payment or rejected a callback."""


@dataclass(frozen=True)
class PaymentStart:
    """What the site does after an order: open `redirect_url` (a gateway page), or
    nothing when it is None and the manager confirms by phone."""

    redirect_url: str | None
    provider_ref: str


@dataclass(frozen=True)
class PaymentEvent:
    """A verified provider callback. `raw_ok` is False when the signature or checksum
    did not match; such an event must never move an order."""

    order_public_id: uuid.UUID
    status: OrderStatus
    provider_ref: str
    raw_ok: bool


@runtime_checkable
class PaymentProvider(Protocol):
    name: str

    def create_payment(self, order: Order) -> PaymentStart: ...

    def parse_callback(self, request: HttpRequest) -> PaymentEvent: ...
