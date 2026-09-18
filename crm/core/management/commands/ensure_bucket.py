"""Create the recordings bucket in MinIO if it does not exist (no-op without MinIO)."""

from django.conf import settings
from django.core.management.base import BaseCommand

from core.storage import MinioStorage, get_storage


class Command(BaseCommand):
    help = "Ensure the MinIO recordings bucket exists."

    def handle(self, *args, **options):
        storage = get_storage()
        if isinstance(storage, MinioStorage):
            storage.ensure_bucket()
            self.stdout.write(f"bucket ready: {settings.RECORDINGS_BUCKET}")
        else:
            self.stdout.write(
                f"MinIO not configured; recordings go to {settings.RECORDINGS_LOCAL_DIR}"
            )
