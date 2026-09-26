"""The manual provider: today's behaviour. No gateway, no redirect, no network call;
the order stays `new` and the manager confirms by phone and moves the status in the
admin (Phase 3b-2a)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from website.payments.base import PaymentEvent, PaymentStart

if TYPE_CHECKING:
    from django.http import HttpRequest

    from website.models import Order


class ManualProvider:
    name = "manual"

    def create_payment(self, order: Order) -> PaymentStart:
        """Nothing to open and nothing written; the order's own public id is the
        reference."""
        return PaymentStart(redirect_url=None, provider_ref=str(order.public_id))

    def parse_callback(self, request: HttpRequest) -> PaymentEvent:
        raise NotImplementedError(
            "the manual provider has no callback: the manager sets the status in the admin"
        )
