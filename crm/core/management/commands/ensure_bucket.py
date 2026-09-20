"""Create the MinIO buckets (recordings, site-media) if they do not exist. No-op
without MinIO."""

from django.conf import settings
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand

from core.storage import MinioMediaStorage, MinioStorage, get_storage


class Command(BaseCommand):
    help = "Ensure the MinIO buckets exist."

    def handle(self, *args, **options):
        storage = get_storage()
        if isinstance(storage, MinioStorage):
            storage.ensure_bucket()
            self.stdout.write(f"bucket ready: {settings.RECORDINGS_BUCKET}")
        else:
            self.stdout.write(
                f"MinIO not configured; recordings go to {settings.RECORDINGS_LOCAL_DIR}"
            )
        if isinstance(default_storage, MinioMediaStorage):
            default_storage.ensure_bucket()
            self.stdout.write(f"bucket ready: {settings.MEDIA_BUCKET}")
