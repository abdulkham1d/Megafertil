from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from leads.models import Lead


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = (
        "phone",
        "name",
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

    @admin.display(description=_("UTM source"), ordering="utm_source")
    def utm_source_(self, obj: Lead) -> str:
        return obj.utm_source

    @admin.display(description=_("UTM campaign"), ordering="utm_campaign")
    def utm_campaign_(self, obj: Lead) -> str:
        return obj.utm_campaign

    @admin.action(description=_("Assign selected leads to me"), permissions=["change"])
    def assign_to_me(self, request, queryset):
        updated = queryset.update(assigned_to=request.user)
        self.message_user(request, _("%(count)d lead(s) assigned to you.") % {"count": updated})
