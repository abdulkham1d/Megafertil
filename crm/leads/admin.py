from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from leads.models import Lead


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = ("phone", "name", "source", "language", "status", "assigned_to", "created_at")
    list_filter = ("status", "source", "language", "assigned_to")
    search_fields = ("phone", "name")
    list_select_related = ("assigned_to",)
    readonly_fields = ("created_at",)
    date_hierarchy = "created_at"
    actions = ("assign_to_me",)

    @admin.action(description=_("Assign selected leads to me"), permissions=["change"])
    def assign_to_me(self, request, queryset):
        updated = queryset.update(assigned_to=request.user)
        self.message_user(request, _("%(count)d lead(s) assigned to you.") % {"count": updated})
