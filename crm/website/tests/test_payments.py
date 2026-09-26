"""Payment adapter (D4-1): an interface with the manual provider only. The provider
(Payme / Click / Uzum) is not chosen, so nothing may reach a gateway and placing an
order must behave exactly as before: the order stays `new` until the manager moves it."""

from __future__ import annotations

import dataclasses
import json
import socket
import uuid

import pytest
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from django.test import Client, RequestFactory

from website.models import Order, OrderStatus, Product, ProductVariant
from website.payments import (
    ManualProvider,
    PaymentError,
    PaymentEvent,
    PaymentProvider,
    PaymentStart,
    get_provider,
)

ORDER_BODY = {
    "session_id": "session-payments",
    "quantity": 1,
    "name": "Aziz",
    "phone": "90 765 43 21",
    "region": "tashkent_city",
    "district": "Yunusobod",
    "address": "Amir Temur 1",
    "delivery_method": "courier",
    "comment": "",
    "lang": "ru",
}


@pytest.fixture(autouse=True)
def _cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def variant(db):
    return ProductVariant.objects.create(
        product=Product.main(),
        sku="MF-180",
        title_uz="180 kapsula",
        title_ru="180 капсул",
        capsules=180,
        price=450000,
    )


def place_order(variant: ProductVariant):
    return Client().post(
        "/api/public/orders",
        json.dumps({**ORDER_BODY, "variant_id": variant.pk}),
        content_type="application/json",
    )


# ------------------------------------------------------------------ provider choice


def test_manual_is_the_default_provider(settings):
    assert settings.PAYMENT_PROVIDER == "manual"
    assert isinstance(get_provider(), ManualProvider)


def test_provider_name_tolerates_case_and_whitespace(settings):
    settings.PAYMENT_PROVIDER = " Manual\r"
    assert isinstance(get_provider(), ManualProvider)


@pytest.mark.parametrize("name", ["payme", "click", "uzum", ""])
def test_unknown_provider_is_a_configuration_error(settings, name):
    """No real adapter exists until the owner chooses one; a typo must not fall back."""
    settings.PAYMENT_PROVIDER = name
    with pytest.raises(ImproperlyConfigured, match="PAYMENT_PROVIDER"):
        get_provider()


def test_manual_provider_satisfies_the_interface():
    provider = get_provider()
    assert isinstance(provider, PaymentProvider)
    assert provider.name == "manual"
    assert issubclass(PaymentError, Exception)


# ------------------------------------------------------------------ manual provider


@pytest.mark.django_db
def test_manual_create_payment_has_no_redirect_and_changes_nothing(variant, monkeypatch):
    assert place_order(variant).status_code == 201
    order = Order.objects.get()
    before = (order.status, order.confirmed_at, order.paid_at, order.updated_at)

    def no_network(*args, **kwargs):
        raise AssertionError("the manual provider must not open a connection (rule 12)")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    start = get_provider().create_payment(order)
    monkeypatch.undo()

    assert start == PaymentStart(redirect_url=None, provider_ref=str(order.public_id))
    order.refresh_from_db()
    assert (order.status, order.confirmed_at, order.paid_at, order.updated_at) == before


def test_manual_provider_has_no_callback():
    request = RequestFactory().post("/api/public/payments/callback", data={})
    with pytest.raises(NotImplementedError):
        ManualProvider().parse_callback(request)


def test_payment_values_are_immutable():
    start = PaymentStart(redirect_url=None, provider_ref="ref")
    event = PaymentEvent(
        order_public_id=uuid.uuid4(), status=OrderStatus.PAID, provider_ref="ref", raw_ok=True
    )
    with pytest.raises(dataclasses.FrozenInstanceError):
        start.redirect_url = "https://example.invalid/pay"  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        event.raw_ok = False  # type: ignore[misc]


# ------------------------------------------------------------------ behaviour unchanged


@pytest.mark.django_db
def test_placing_an_order_is_unchanged(variant):
    """Same response shape as before D4-1, and the order waits for the manager."""
    r = place_order(variant)
    assert r.status_code == 201, r.content
    assert set(r.json()) == {"id", "amount", "currency"}
    order = Order.objects.get()
    assert str(order.public_id) == r.json()["id"]
    assert order.status == OrderStatus.NEW
    assert order.confirmed_at is None and order.paid_at is None
