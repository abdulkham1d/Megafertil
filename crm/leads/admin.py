from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html
from django.utils.text import capfirst
from django.utils.translation import gettext_lazy as _

from core.audit import log_action
from leads.models import Lead

# The admin loads after every app is ready, so the website models import cleanly here.
from website.models import Order, TestSubmission

# Lead.name's verbose name is the shared "name" msgid, which reads «название» (a product
# name); a lead is a person, so the list column and the form field carry their own label.
PERSON_NAME = _("person name")


class ReadOnlyInline(admin.TabularInline):
    """The lead page shows the person's history; records are edited on their own pages."""

    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class TestSubmissionInline(ReadOnlyInline):
    model = TestSubmission
    fields = ("record", "started_at", "finished_at", "lang", "result_key", "wants_contact")
    readonly_fields = fields

    @admin.display(description="id")
    def record(self, obj: TestSubmission) -> str:
        url = reverse("admin:website_testsubmission_change", args=[obj.pk])
        return format_html('<a href="{}">{}</a>', url, str(obj.pk)[:8])


class OrderInline(ReadOnlyInline):
    model = Order
    fields = ("record", "created_at", "variant", "quantity", "amount", "status")
    readonly_fields = fields

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("variant")

    @admin.display(description="id")
    def record(self, obj: Order) -> str:
        url = reverse("admin:website_order_change", args=[obj.pk])
        return format_html('<a href="{}">#{}</a>', url, obj.pk)


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = (
        "phone",
        "person_name",
        "status",
        "source",
        "region",
        "utm_source_",
        "utm_campaign_",
        "language",
        "assigned_to",
        "updated_at",
        "created_at",
    )
    list_filter = ("status", "source", "region", "utm_source", "language", "assigned_to")
    search_fields = ("phone", "name", "utm_campaign")
    list_select_related = ("assigned_to",)
    readonly_fields = ("created_at", "updated_at")
    date_hierarchy = "created_at"
    actions = ("assign_to_me",)
    inlines = (TestSubmissionInline, OrderInline)

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        formfield = super().formfield_for_dbfield(db_field, request, **kwargs)
        if db_field.name == "name" and formfield is not None:
            formfield.label = capfirst(PERSON_NAME)
        return formfield

    @admin.display(description=PERSON_NAME, ordering="name")
    def person_name(self, obj: Lead) -> str:
        return obj.name

    @admin.display(description=_("UTM source"), ordering="utm_source")
    def utm_source_(self, obj: Lead) -> str:
        return obj.utm_source

    @admin.display(description=_("UTM campaign"), ordering="utm_campaign")
    def utm_campaign_(self, obj: Lead) -> str:
        return obj.utm_campaign

    @admin.action(description=_("Assign selected leads to me"), permissions=["change"])
    def assign_to_me(self, request, queryset):
        leads = list(queryset)
        updated = queryset.update(assigned_to=request.user)
        for lead in leads:
            log_action(request.user, lead, "assign_to_me")
        self.message_user(request, _("%(count)d lead(s) assigned to you.") % {"count": updated})
