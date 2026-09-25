import mimetypes

from django.apps import AppConfig
from django.db.models.signals import post_migrate


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "core"
    verbose_name = "Core"

    def ready(self) -> None:
        from core.roles import ensure_roles

        # Groups and their permissions are created on every `migrate`, after every app's
        # permissions exist. Idempotent, so re-running is safe.
        post_migrate.connect(ensure_roles, dispatch_uid="core.ensure_roles")
        # The slim image's and Windows Python's type tables lack these; uploads and the
        # /media view guess the Content-Type from the file name.
        mimetypes.add_type("image/webp", ".webp")
        mimetypes.add_type("image/avif", ".avif")
