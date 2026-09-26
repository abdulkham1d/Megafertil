"""Django admin for the website (TZ §20): the client edits prices, product texts,
FAQ, articles and reviews here; consultants work orders; the funnel view shows the
TZ §13 report for a period: counters, conversion, average cheque, repeat purchases,
top, landing and exit pages, and the latest test sessions and visits."""

from django.contrib import admin
from django.utils import timezone
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _

from core.audit import log_action
from core.filters import DefaultBooleanFilter
from leads.models import LeadStatus
from website import analytics

# re-exported: `website.admin.funnel_counts` predates the analytics module
from website.analytics import funnel_counts as funnel_counts
from website.models import (
    FAQ,
    Article,
    FunnelEvent,
    Order,
    OrderStatus,
    Product,
    ProductBlock,
    ProductMedia,
    ProductSection,
    ProductVariant,
    Review,
    SiteSettings,
    TestDefinition,
    TestSubmission,
    Visit,
)

# the funnel page's ?period= links, in the order they are shown, and its ?from=&to= range
PERIOD_PARAM = "period"
RANGE_PARAMS = ("from", "to")
PERIOD_LABELS = {
    "today": _("Today"),
    "7d": _("7 days"),
    "30d": _("30 days"),
    "all": _("All time"),
}


class SingletonAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not self.model.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SiteSettings)
class SiteSettingsAdmin(SingletonAdmin):
    fieldsets = (
        (None, {"fields": ("brand_name_uz", "brand_name_ru", "phone", "telegram", "currency")}),
        (_("Delivery"), {"fields": ("delivery_text_uz", "delivery_text_ru")}),
        (_("Order note"), {"fields": ("order_note_uz", "order_note_ru")}),
    )


class ProductSectionInline(admin.StackedInline):
    model = ProductSection
    extra = 0
    fields = ("key", "text_uz", "text_ru", "source_kb", "approved", "approved_by", "approved_at")
    readonly_fields = ("approved_by", "approved_at")


class ProductVariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 0
    fields = ("sku", "title_uz", "title_ru", "capsules", "price", "old_price", "active", "order")


class ProductMediaInline(admin.TabularInline):
    model = ProductMedia
    extra = 0
    fields = ("kind", "file", "title_uz", "title_ru", "order", "published")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "active", "updated_at")
    inlines = (ProductVariantInline, ProductSectionInline, ProductMediaInline)

    def has_approve_permission(self, request, obj=None):
        return request.user.has_perm("website.approve_productsection")


@admin.register(ProductVariant)
class ProductVariantAdmin(admin.ModelAdmin):
    """TZ §20: the admin changes prices here without a programmer."""

    list_display = ("sku", "title_ru", "capsules", "price", "old_price", "active", "order")
    list_editable = ("price", "old_price", "active", "order")
    ordering = ("order",)


@admin.register(ProductSection)
class ProductSectionAdmin(admin.ModelAdmin):
    list_display = ("product", "key", "source_kb", "approved", "approved_by", "updated_at")
    list_filter = ("approved", "key")
    readonly_fields = ("approved_by", "approved_at")
    actions = ("approve",)

    def has_approve_permission(self, request, obj=None):
        return request.user.has_perm("website.approve_productsection")

    @admin.action(description=_("Approve selected product sections"), permissions=["approve"])
    def approve(self, request, queryset):
        count = 0
        for section in queryset.filter(approved=False):
            section.approve(request.user)
            log_action(request.user, section, "approve")
            count += 1
        self.message_user(request, _("%(count)d section(s) approved.") % {"count": count})


@admin.register(ProductBlock)
class ProductBlockAdmin(admin.ModelAdmin):
    list_display = (
        "__str__",
        "kind",
        "order",
        "sources",
        "approved",
        "active",
        "approved_by",
        "updated_at",
    )
    list_filter = ("approved", "active", "kind")
    list_editable = ("order", "active")
    search_fields = ("slug", "title_ru", "title_uz", "text_ru", "text_uz")
    readonly_fields = ("approved_by", "approved_at", "updated_at")
    fieldsets = (
        (
            None,
            {"fields": ("product", "kind", "slug", "order", "active", "source_kb", "review_note")},
        ),
        (_("Russian"), {"fields": ("title_ru", "text_ru")}),
        (_("Uzbek"), {"fields": ("title_uz", "text_uz")}),
        (_("Approval"), {"fields": ("approved", "approved_by", "approved_at", "updated_at")}),
    )
    actions = ("approve",)

    @admin.display(description=_("KB sources"))
    def sources(self, obj: ProductBlock) -> str:
        return ", ".join(f"Q{n}" for n in obj.source_kb)

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if not request.user.has_perm("website.approve_productblock"):
            fields.append("approved")
        return fields

    def has_approve_permission(self, request, obj=None):
        return request.user.has_perm("website.approve_productblock")

    @admin.action(description=_("Approve selected product blocks"), permissions=["approve"])
    def approve(self, request, queryset):
        count = 0
        for block in queryset.filter(approved=False):
            block.approve(request.user)
            log_action(request.user, block, "approve")
            count += 1
        self.message_user(request, _("%(count)d block(s) approved.") % {"count": count})


@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ("__str__", "order", "published_uz", "published_ru", "source_kb", "updated_at")
    list_filter = ("published_uz", "published_ru")
    list_editable = ("order", "published_uz", "published_ru")
    search_fields = ("question_uz", "question_ru", "answer_uz", "answer_ru")


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ("__str__", "category", "published_uz", "published_ru", "published_at", "author")
    list_filter = ("category", "published_uz", "published_ru")
    search_fields = ("slug", "title_uz", "title_ru")
    prepopulated_fields = {"slug": ("title_ru",)}
    fieldsets = (
        (None, {"fields": ("slug", "category", "author", "cover", "published_at")}),
        (
            _("Uzbek"),
            {"fields": ("title_uz", "lead_uz", "body_uz", "meta_description_uz", "published_uz")},
        ),
        (
            _("Russian"),
            {"fields": ("title_ru", "lead_ru", "body_ru", "meta_description_ru", "published_ru")},
        ),
    )


class VerifiedFilter(DefaultBooleanFilter):
    title = _("verified")
    parameter_name = "verified"
    default = "no"
    labels = {"yes": _("Verified"), "no": _("Awaiting verification")}


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "rating", "verified", "verified_by", "created_at")
    list_filter = (VerifiedFilter, "rating")
    readonly_fields = ("verified_by", "verified_at", "created_at")
    actions = ("verify",)

    def has_verify_permission(self, request, obj=None):
        return request.user.has_perm("website.verify_review")

    @admin.action(description=_("Mark selected reviews as verified"), permissions=["verify"])
    def verify(self, request, queryset):
        count = 0
        for review in queryset.filter(verified=False):
            review.verify(request.user)
            log_action(request.user, review, "verify")
            count += 1
        self.message_user(request, _("%(count)d review(s) verified.") % {"count": count})


@admin.register(TestDefinition)
class TestDefinitionAdmin(admin.ModelAdmin):
    list_display = ("version", "approved", "approved_by", "approved_at", "updated_at")
    readonly_fields = ("checksum", "approved", "approved_by", "approved_at", "updated_at")
    fields = ("version", "yaml_text", "checksum", "approved", "approved_by", "approved_at")
    actions = ("approve",)

    def has_approve_permission(self, request, obj=None):
        return request.user.has_perm("website.approve_testdefinition")

    @admin.action(description=_("Approve the free test (client sign-off)"), permissions=["approve"])
    def approve(self, request, queryset):
        for definition in queryset:
            definition.approve(request.user)
            log_action(request.user, definition, "approve")
        self.message_user(request, _("Test definition approved."))


@admin.register(TestSubmission)
class TestSubmissionAdmin(admin.ModelAdmin):
    list_display = (
        "short_id",
        "lang",
        "verdict",
        "wants_contact",
        "lead",
        "started_at",
        "finished_at",
    )
    list_filter = ("verdict", "wants_contact", "lang")
    readonly_fields = [f.name for f in TestSubmission._meta.fields]
    search_fields = ("lead__phone", "lead__name")
    list_select_related = ("lead",)

    @admin.display(description="id")
    def short_id(self, obj):
        return str(obj.id)[:8]

    def has_add_permission(self, request):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "created_at",
        "status",
        "name",
        "phone",
        "variant",
        "quantity",
        "amount",
        "delivery_method",
        "region",
        "lead_status",
    )
    list_filter = ("status", "delivery_method", "region", "variant", "created_at")
    list_select_related = ("variant", "lead")
    date_hierarchy = "created_at"
    search_fields = ("phone", "name", "public_id")

    @admin.display(description=_("lead status"), ordering="lead__status")
    def lead_status(self, obj: Order) -> str:
        return obj.lead.get_status_display() if obj.lead_id else ""

    readonly_fields = (
        "public_id",
        "unit_price",
        "amount",
        "currency",
        "created_at",
        "updated_at",
        "visit",
    )
    list_select_related = ("variant", "lead")
    actions = ("mark_confirmed", "mark_paid", "mark_delivered")
    date_hierarchy = "created_at"

    def _move(self, request, queryset, status, stamp, lead_status, message):
        now = timezone.now()
        count = 0
        for order in queryset.exclude(status=OrderStatus.CANCELLED):
            order.status = status
            setattr(order, stamp, now)
            order.save(update_fields=["status", stamp, "updated_at"])
            order.lead.advance_status(lead_status)
            log_action(request.user, order, message)
            count += 1
        self.message_user(request, _("%(count)d order(s) updated.") % {"count": count})

    @admin.action(description=_("Mark as confirmed"), permissions=["change"])
    def mark_confirmed(self, request, queryset):
        self._move(
            request,
            queryset,
            OrderStatus.CONFIRMED,
            "confirmed_at",
            LeadStatus.MANAGER_CONTACTED,
            "mark_confirmed",
        )

    @admin.action(description=_("Mark as paid"), permissions=["change"])
    def mark_paid(self, request, queryset):
        self._move(request, queryset, OrderStatus.PAID, "paid_at", LeadStatus.PAID, "mark_paid")

    @admin.action(description=_("Mark as delivered"), permissions=["change"])
    def mark_delivered(self, request, queryset):
        self._move(
            request,
            queryset,
            OrderStatus.DELIVERED,
            "delivered_at",
            LeadStatus.DELIVERED,
            "mark_delivered",
        )


@admin.register(Visit)
class VisitAdmin(admin.ModelAdmin):
    list_display = (
        "session_id",
        "lang",
        "utm_source",
        "utm_campaign",
        "landing_path",
        "first_seen",
        "events_count",
    )
    list_filter = ("utm_source", "utm_campaign", "lang")
    search_fields = ("session_id", "utm_campaign")
    readonly_fields = [f.name for f in Visit._meta.fields]


@admin.register(FunnelEvent)
class FunnelEventAdmin(admin.ModelAdmin):
    """The funnel report (TZ §13) for a period (?period= or ?from=&to=): counters,
    conversion, average cheque, repeat purchases, top / landing / exit pages and the
    latest test sessions and visits. The raw rows are hidden in the template and the
    model is off the sidebar (owner, 2026-09-22); events are still recorded and the
    report comes from them."""

    change_list_template = "admin/website/funnel.html"
    list_display = ("ts", "event", "path", "lang", "visit", "lead")
    list_filter = ("event", "lang")
    date_hierarchy = "ts"
    readonly_fields = [f.name for f in FunnelEvent._meta.fields]
    list_select_related = ("visit", "lead")

    def has_add_permission(self, request):
        return False

    def changelist_view(self, request, extra_context=None):
        params = request.GET
        period, rejected = analytics.choose_period(
            params.get(PERIOD_PARAM), *(params.get(key) for key in RANGE_PARAMS)
        )
        own = [key for key in (PERIOD_PARAM, *RANGE_PARAMS) if key in params]
        if own:
            # not model fields: the change list would reject them as lookups (?e=1)
            query = params.copy()
            for key in own:
                del query[key]
            request.GET = query
        extra = {
            **(extra_context or {}),
            "period": period,
            "range_rejected": rejected,
            "periods": [
                {"key": key, "label": PERIOD_LABELS[key], "active": key == period.key}
                for key in analytics.PERIODS
            ],
            **analytics.report(period.date_from, period.date_to, lang=get_language()),
        }
        return super().changelist_view(request, extra_context=extra)
