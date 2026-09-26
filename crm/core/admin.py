from django.contrib import admin
from django.contrib.admin.models import LogEntry

from core.audit import LOGIN, LOGOUT, describe, mask_phones
from core.models import ServiceToken
from core.roles import ROLE_ADMIN, role_of


@admin.register(ServiceToken)
class ServiceTokenAdmin(admin.ModelAdmin):
    """Tokens are issued by `manage.py create_service_token` so the secret is shown once;
    the admin can only rename or deactivate them."""

    list_display = ("name", "active", "created_at", "last_used_at")
    list_filter = ("active",)
    readonly_fields = ("created_at", "last_used_at")
    fields = ("name", "active", "created_at", "last_used_at")

    def has_add_permission(self, request):
        return False


@admin.register(LogEntry)
class LogEntryAdmin(admin.ModelAdmin):
    """Administrator action log (TZ §21): Django's own LogEntry rows, read-only, for the
    admin role only. Django writes the add / change / delete forms; core.audit writes
    the bulk actions, the CRM UI review actions and logins. Nobody edits or deletes a
    row here, superusers included."""

    date_hierarchy = "action_time"
    list_display = (
        "action_time",
        "user",
        "content_type",
        "object_label",
        "action_flag",
        "message",
    )
    list_filter = (
        "action_flag",
        ("content_type", admin.RelatedOnlyFieldListFilter),
        ("user", admin.RelatedOnlyFieldListFilter),
    )
    search_fields = ("object_repr", "change_message", "user__username")
    list_select_related = ("user", "content_type")
    fields = (
        "action_time",
        "user",
        "content_type",
        "object_id",
        "object_label",
        "action_flag",
        "message",
    )
    readonly_fields = fields

    @admin.display(description=LogEntry._meta.get_field("object_repr").verbose_name)
    def object_label(self, obj: LogEntry) -> str:
        # Django's own rows store str(obj), which for orders and escalations is a phone
        return mask_phones(obj.object_repr)

    @admin.display(description=LogEntry._meta.get_field("change_message").verbose_name)
    def message(self, obj: LogEntry) -> str:
        return describe(obj)

    def _is_admin(self, request) -> bool:
        return role_of(request.user) == ROLE_ADMIN

    def has_module_permission(self, request):
        return self._is_admin(request)

    def has_view_permission(self, request, obj=None):
        return self._is_admin(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


def recent_actions(request):
    """The admin index's "Recent actions" panel lists what the user changed. Logins and
    logouts stay on the log page: a few of them would push every real edit off the
    panel, and a consultant's own login would link to a user page they may not open."""
    return LogEntry.objects.select_related("content_type", "user").exclude(
        change_message__in=(LOGIN, LOGOUT)
    )


# AdminSite.get_log_entries (Django 5.1+) feeds that panel. The project runs the default
# site, so the hook is set on it here instead of swapping in an AdminSite subclass.
admin.site.get_log_entries = recent_actions
