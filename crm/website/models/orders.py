"""Orders from the website (TZ §14). Payment is manual in Phase 3b-2a: the manager
confirms by phone and moves the status; the gateway arrives in 3b-2b."""

import uuid

from django.db import models
from django.utils.translation import gettext_lazy as _

from core.choices import Language
from core.models import phone_validator


class DeliveryMethod(models.TextChoices):
    COURIER = "courier", _("Courier")
    PICKUP = "pickup", _("Pickup")
    POST = "post", _("Post")


class OrderStatus(models.TextChoices):
    NEW = "new", _("New")
    CONFIRMED = "confirmed", _("Confirmed")
    PAID = "paid", _("Paid")
    DELIVERED = "delivered", _("Delivered")
    CANCELLED = "cancelled", _("Cancelled")


class Order(models.Model):
    public_id = models.UUIDField(_("public id"), default=uuid.uuid4, unique=True, editable=False)
    lead = models.ForeignKey(
        "leads.Lead", verbose_name=_("lead"), on_delete=models.PROTECT, related_name="orders"
    )
    visit = models.ForeignKey(
        "website.Visit",
        verbose_name=_("visit"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="orders",
    )
    variant = models.ForeignKey(
        "website.ProductVariant",
        verbose_name=_("product variant"),
        on_delete=models.PROTECT,
        related_name="orders",
    )
    quantity = models.PositiveSmallIntegerField(_("quantity"), default=1)
    unit_price = models.DecimalField(
        _("unit price"), max_digits=12, decimal_places=0, null=True, blank=True
    )
    amount = models.DecimalField(
        _("amount"), max_digits=12, decimal_places=0, null=True, blank=True
    )
    currency = models.CharField(_("currency"), max_length=8, default="UZS")
    name = models.CharField(_("name"), max_length=120)
    phone = models.CharField(_("phone"), max_length=20, validators=[phone_validator])
    region = models.CharField(_("region"), max_length=40)
    district = models.CharField(_("district"), max_length=120, blank=True)
    address = models.CharField(_("address"), max_length=300, blank=True)
    delivery_method = models.CharField(
        _("delivery method"), max_length=10, choices=DeliveryMethod.choices
    )
    comment = models.TextField(_("comment"), blank=True)
    lang = models.CharField(_("language"), max_length=2, choices=Language.choices)
    status = models.CharField(
        _("status"), max_length=12, choices=OrderStatus.choices, default=OrderStatus.NEW
    )
    confirmed_at = models.DateTimeField(_("confirmed at"), null=True, blank=True)
    paid_at = models.DateTimeField(_("paid at"), null=True, blank=True)
    delivered_at = models.DateTimeField(_("delivered at"), null=True, blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("order")
        verbose_name_plural = _("orders")
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"#{self.pk} {self.phone} {self.variant.sku}×{self.quantity}"
