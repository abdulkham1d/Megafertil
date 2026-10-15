"""Django file storage for the website's uploaded media (product photos, certificates,
article covers): MinIO in the compose stack, served by `core.views.media`. The call
recording storage that used to live here went with the voice agent (owner, 2026-10-15)."""

from __future__ import annotations

import io
import logging
import mimetypes
from dataclasses import dataclass

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import Storage

log = logging.getLogger(__name__)


class MediaNotFoundError(FileNotFoundError):
    pass


@dataclass(frozen=True)
class StoredObject:
    data: bytes
    content_type: str


class MinioMediaStorage(Storage):
    """`STORAGES["default"]` in the compose stack: uploads land in the `site-media`
    bucket and are served by `core.views.media` (proxied by the website). Public
    content only (product photos, certificates, article covers)."""

    def __init__(self, bucket: str | None = None):
        self.bucket = bucket or settings.MEDIA_BUCKET
        self._client = None

    @property
    def client(self):
        if self._client is None:
            from minio import Minio

            self._client = Minio(
                settings.MINIO_ENDPOINT,
                access_key=settings.MINIO_ACCESS_KEY,
                secret_key=settings.MINIO_SECRET_KEY,
                secure=settings.MINIO_SECURE,
            )
        return self._client

    def ensure_bucket(self) -> None:
        if not self.client.bucket_exists(self.bucket):
            self.client.make_bucket(self.bucket)
            log.info("created bucket %s", self.bucket)

    def _open(self, name: str, mode: str = "rb"):
        return ContentFile(self.get_object(name).data, name=name)

    def _save(self, name: str, content) -> str:
        data = content.read()
        content_type = getattr(content, "content_type", None) or mimetypes.guess_type(name)[0]
        self.client.put_object(
            self.bucket,
            name,
            io.BytesIO(data),
            length=len(data),
            content_type=content_type or "application/octet-stream",
        )
        return name

    def exists(self, name: str) -> bool:
        from minio.error import S3Error

        try:
            self.client.stat_object(self.bucket, name)
            return True
        except S3Error:
            return False

    def delete(self, name: str) -> None:
        self.client.remove_object(self.bucket, name)

    def size(self, name: str) -> int:
        return int(self.client.stat_object(self.bucket, name).size or 0)

    def url(self, name: str) -> str:
        return f"{settings.MEDIA_URL}{name}"

    def get_object(self, name: str) -> StoredObject:
        from minio.error import S3Error

        try:
            response = self.client.get_object(self.bucket, name)
        except S3Error as exc:
            if exc.code in {"NoSuchKey", "NoSuchBucket"}:
                raise MediaNotFoundError(name) from exc
            raise
        try:
            data = response.read()
            content_type = response.headers.get("Content-Type") or "application/octet-stream"
        finally:
            response.close()
            response.release_conn()
        return StoredObject(data, content_type)
