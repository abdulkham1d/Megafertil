"""Create the MinIO bucket for the website's media (site-media) if it does not exist. No-op
without MinIO."""

from django.conf import settings
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand

from core.storage import MinioMediaStorage


class Command(BaseCommand):
    help = "Ensure the MinIO media bucket exists."

    def handle(self, *args, **options):
        if isinstance(default_storage, MinioMediaStorage):
            default_storage.ensure_bucket()
            self.stdout.write(f"bucket ready: {settings.MEDIA_BUCKET}")
        else:
            self.stdout.write(f"MinIO not configured; media goes to {settings.MEDIA_ROOT}")
