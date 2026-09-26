from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from core.audit import log_action
from core.filters import DefaultBooleanFilter
from kb.models import KBEntry, KBReviewEvent, ReviewAction, UzStatus


class NeedsReviewFilter(DefaultBooleanFilter):
    title = _("needs review")
    parameter_name = "needs_review"
    default = "yes"
    labels = {"yes": _("Awaiting review"), "no": _("Reviewed")}


class UzStatusFilter(admin.SimpleListFilter):
    """Uzbek text state; no default so the needs_review default list stays intact."""

    title = _("Uzbek status")
    parameter_name = "uz_status"

    def lookups(self, request, model_admin):
        return UzStatus.choices

    def queryset(self, request, queryset):
        if self.value() in UzStatus.values:
            return queryset.filter(uz_status=self.value())
        return queryset


class ReviewEventInline(admin.TabularInline):
    """Audit trail of the review actions (read-only)."""

    model = KBReviewEvent
    extra = 0
    can_delete = False
    fields = ("action", "user", "created_at")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(KBEntry)
class KBEntryAdmin(admin.ModelAdmin):
    list_display = (
        "number",
        "section",
        "question_short",
        "risk_tier",
        "needs_review",
        "uz_status",
        "active",
        "approved_by",
        "approved_at",
    )
    list_filter = (NeedsReviewFilter, UzStatusFilter, "risk_tier", "active", "section")
    search_fields = ("number", "question_ru", "answer_ru", "question_uz", "answer_uz")
    readonly_fields = ("approved_by", "approved_at", "uz_approved_by", "uz_approved_at")
    ordering = ("number",)
    actions = ("approve", "approve_uz")
    inlines = (ReviewEventInline,)
    fieldsets = (
        (None, {"fields": ("number", "section", "risk_tier", "active")}),
        (_("Russian"), {"fields": ("question_ru", "answer_ru")}),
        (
            _("Uzbek"),
            {
                "fields": (
                    "question_uz",
                    "answer_uz",
                    "uz_status",
                    "uz_approved_by",
                    "uz_approved_at",
                )
            },
        ),
        (
            _("Review"),
            {"fields": ("needs_review", "review_note", "approved_by", "approved_at")},
        ),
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
            log_action(request.user, entry, ReviewAction.APPROVE_RU.value)
            count += 1
        self.message_user(request, _("%(count)d entry(ies) approved.") % {"count": count})

    def has_approve_uz_permission(self, request, obj=None):
        return request.user.has_perm("kb.approve_uz_kbentry")

    @admin.action(
        description=_("Approve Uzbek text of selected entries"), permissions=["approve_uz"]
    )
    def approve_uz(self, request, queryset):
        approved = skipped = 0
        for entry in queryset.exclude(uz_status="approved"):
            if entry.approve_uz(request.user):
                log_action(request.user, entry, ReviewAction.APPROVE_UZ.value)
                approved += 1
            else:
                skipped += 1
        self.message_user(
            request,
            _("%(approved)d Uzbek text(s) approved, %(skipped)d skipped (no Uzbek text).")
            % {"approved": approved, "skipped": skipped},
        )
