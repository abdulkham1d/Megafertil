from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from core.filters import DefaultBooleanFilter
from kb.models import KBEntry


class NeedsReviewFilter(DefaultBooleanFilter):
    title = _("needs review")
    parameter_name = "needs_review"
    default = "yes"
    labels = {"yes": _("Awaiting review"), "no": _("Reviewed")}


@admin.register(KBEntry)
class KBEntryAdmin(admin.ModelAdmin):
    list_display = (
        "number",
        "section",
        "question_short",
        "risk_tier",
        "needs_review",
        "active",
        "approved_by",
        "approved_at",
    )
    list_filter = (NeedsReviewFilter, "risk_tier", "active", "section")
    search_fields = ("number", "question_ru", "answer_ru", "question_uz", "answer_uz")
    readonly_fields = ("approved_by", "approved_at")
    ordering = ("number",)
    actions = ("approve",)
    fieldsets = (
        (None, {"fields": ("number", "section", "risk_tier", "active")}),
        (_("Russian"), {"fields": ("question_ru", "answer_ru")}),
        (_("Uzbek"), {"fields": ("question_uz", "answer_uz")}),
        (_("Review"), {"fields": ("needs_review", "approved_by", "approved_at")}),
    )

    @admin.display(description=_("question"), ordering="question_ru")
    def question_short(self, obj):
        text = obj.question_ru
        return text if len(text) <= 90 else text[:87] + "…"

    def has_approve_permission(self, request, obj=None):
        return request.user.has_perm("kb.approve_kbentry")

    @admin.action(
        description=_("Approve selected entries (client sign-off)"), permissions=["approve"]
    )
    def approve(self, request, queryset):
        count = 0
        for entry in queryset.filter(needs_review=True):
            entry.approve(request.user)
            count += 1
        self.message_user(request, _("%(count)d entry(ies) approved.") % {"count": count})
