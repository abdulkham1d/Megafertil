import json

from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from calls.models import Call, OutboundTask, Turn
from escalations.models import Escalation


class EscalationInline(admin.TabularInline):
    model = Escalation
    extra = 0
    can_delete = False
    fields = ("reason", "callback_phone", "assigned_to", "resolved", "resolved_at", "created_at")
    readonly_fields = fields
    show_change_link = True

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Call)
class CallAdmin(admin.ModelAdmin):
    """Call page = header fields + audio player + transcript (custom template)."""

    change_form_template = "admin/calls/call/change_form.html"
    list_display = (
        "id",
        "started_at",
        "direction",
        "from_number",
        "to_number",
        "language_detected",
        "outcome",
        "duration_s",
        "has_recording",
        "needs_review",
        "lead",
    )
    list_filter = ("outcome", "direction", "language_detected", "needs_review", "final_state")
    search_fields = ("from_number", "to_number", "lead__name", "turns__text")
    list_select_related = ("lead",)
    date_hierarchy = "started_at"
    ordering = ("-started_at",)
    inlines = (EscalationInline,)
    readonly_fields = (
        "direction",
        "from_number",
        "to_number",
        "started_at",
        "ended_at",
        "duration_s",
        "language_detected",
        "final_state",
        "outcome",
        "intake_pretty",
        "recording_url",
    )
    fieldsets = (
        (None, {"fields": ("lead", "direction", "from_number", "to_number", "needs_review")}),
        (_("Timing"), {"fields": ("started_at", "ended_at", "duration_s")}),
        (_("Result"), {"fields": ("language_detected", "final_state", "outcome", "intake_pretty")}),
        (_("Storage"), {"fields": ("recording_url",), "classes": ("collapse",)}),
    )

    def has_add_permission(self, request):
        return False  # calls are created by the agent worker through the API

    @admin.display(description=_("recording"), boolean=True)
    def has_recording(self, obj):
        return bool(obj.recording_url)

    @admin.display(description=_("intake"))
    def intake_pretty(self, obj):
        if not obj.intake_json:
            return "—"
        return format_html(
            '<pre style="margin:0;white-space:pre-wrap">{}</pre>',
            json.dumps(obj.intake_json, ensure_ascii=False, indent=2),
        )

    def change_view(self, request, object_id, form_url="", extra_context=None):
        call = self.get_object(request, object_id)
        extra_context = dict(extra_context or {})
        if call is not None:
            extra_context["recording_src"] = (
                reverse("calls:recording", args=[call.pk]) if call.recording_url else ""
            )
            extra_context["transcript"] = list(
                call.turns.select_related("kb_entry").order_by("idx")
            )
        return super().change_view(request, object_id, form_url, extra_context=extra_context)


@admin.register(Turn)
class TurnAdmin(admin.ModelAdmin):
    """Searchable flat list; the readable transcript lives on the Call page."""

    list_display = (
        "call",
        "idx",
        "ts",
        "speaker",
        "lang",
        "intent",
        "state",
        "kb_entry",
        "latency_ms",
    )
    list_filter = ("speaker", "lang", "intent", "state")
    search_fields = ("text", "call__from_number")
    list_select_related = ("call", "kb_entry")
    readonly_fields = [f.name for f in Turn._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(OutboundTask)
class OutboundTaskAdmin(admin.ModelAdmin):
    list_display = ("lead", "scheduled_at", "attempts", "result")
    list_filter = ("result",)
    list_select_related = ("lead",)
    autocomplete_fields = ("lead",)
