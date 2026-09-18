from django.contrib import admin

from core.models import ServiceToken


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
