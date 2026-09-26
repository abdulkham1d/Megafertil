from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from core.audit import log_action
from core.filters import DefaultBooleanFilter
from escalations.models import Escalation


class ResolvedFilter(DefaultBooleanFilter):
    title = _("resolved")
    parameter_name = "resolved"
    default = "no"
    labels = {"yes": _("Resolved"), "no": _("Open")}


@admin.register(Escalation)
class EscalationAdmin(admin.ModelAdmin):
    list_display = (
        "created_at",
        "reason",
        "callback_phone",
        "call_link",
        "assigned_to",
        "resolved",
        "resolved_at",
    )
    list_filter = (ResolvedFilter, "reason", "assigned_to")
    search_fields = ("callback_phone", "notes", "call__from_number")
    list_select_related = ("call", "assigned_to")
    readonly_fields = ("call", "reason", "created_at", "resolved_at")
    fields = (
        "call",
        "reason",
        "callback_phone",
        "assigned_to",
        "resolved",
        "resolved_at",
        "notes",
        "created_at",
    )
    date_hierarchy = "created_at"
    actions = ("assign_to_me", "mark_resolved")

    @admin.display(description=_("call"), ordering="call__started_at")
    def call_link(self, obj):
        url = reverse("admin:calls_call_change", args=[obj.call_id])
        return format_html('<a href="{}">#{} {}</a>', url, obj.call_id, obj.call.caller_number)

    @admin.action(description=_("Assign selected escalations to me"), permissions=["change"])
    def assign_to_me(self, request, queryset):
        escalations = list(queryset)
        updated = queryset.update(assigned_to=request.user)
        for escalation in escalations:
            log_action(request.user, escalation, "assign_to_me")
        self.message_user(
            request, _("%(count)d escalation(s) assigned to you.") % {"count": updated}
        )

    @admin.action(description=_("Mark selected escalations resolved"), permissions=["change"])
    def mark_resolved(self, request, queryset):
        count = 0
        for escalation in queryset.filter(resolved=False):
            escalation.resolve(request.user)
            log_action(request.user, escalation, "mark_resolved")
            count += 1
        self.message_user(request, _("%(count)d escalation(s) resolved.") % {"count": count})
