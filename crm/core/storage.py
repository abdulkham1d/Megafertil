"""Recording storage: MinIO in the compose stack, a local folder on a laptop and in tests.

Recording locations are stored on `Call.recording_url` as an opaque URL:
    s3://<bucket>/<key>      object in MinIO
    local://<key>            file under settings.RECORDINGS_LOCAL_DIR
The admin never hands these to the browser; `calls.views.recording` streams the bytes
behind the admin login (CLAUDE.md 2.12: recordings stay in-country, behind auth).
"""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol
from urllib.parse import urlparse

from django.conf import settings

log = logging.getLogger(__name__)

WAV_CONTENT_TYPE = "audio/wav"


class RecordingNotFoundError(FileNotFoundError):
    pass


@dataclass(frozen=True)
class StoredObject:
    data: bytes
    content_type: str


class RecordingStorage(Protocol):
    def put(self, key: str, data: bytes, content_type: str = WAV_CONTENT_TYPE) -> str: ...

    def get(self, url: str) -> StoredObject: ...


def recording_key(call_id: int, started_at: datetime, ext: str = "wav") -> str:
    return f"calls/{started_at:%Y/%m/%d}/{call_id}.{ext}"


def parse_url(url: str) -> tuple[str, str, str]:
    """-> (scheme, bucket, key). For local:// the bucket is ''."""
    parsed = urlparse(url)
    if parsed.scheme == "s3":
        return "s3", parsed.netloc, parsed.path.lstrip("/")
    if parsed.scheme == "local":
        return "local", "", (parsed.netloc + parsed.path).lstrip("/")
    raise ValueError(f"unsupported recording url {url!r}")


class LocalStorage:
    """Filesystem fallback. Never used in the compose stack."""

    def __init__(self, root: Path):
        self.root = Path(root)

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if self.root.resolve() not in path.parents:
            raise ValueError("key escapes the storage root")
        return path

    def put(self, key: str, data: bytes, content_type: str = WAV_CONTENT_TYPE) -> str:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return f"local://{key}"

    def get(self, url: str) -> StoredObject:
        scheme, _bucket, key = parse_url(url)
        if scheme != "local":
            raise ValueError(f"LocalStorage cannot read {url!r}")
        path = self._path(key)
        if not path.exists():
            raise RecordingNotFoundError(url)
        return StoredObject(path.read_bytes(), WAV_CONTENT_TYPE)


class MinioStorage:
    def __init__(self, endpoint: str, access_key: str, secret_key: str, bucket: str, secure: bool):
        from minio import Minio

        self.bucket = bucket
        self.client = Minio(endpoint, access_key=access_key, secret_key=secret_key, secure=secure)

    def ensure_bucket(self) -> None:
        if not self.client.bucket_exists(self.bucket):
            self.client.make_bucket(self.bucket)
            log.info("created bucket %s", self.bucket)

    def put(self, key: str, data: bytes, content_type: str = WAV_CONTENT_TYPE) -> str:
        self.client.put_object(
            self.bucket, key, io.BytesIO(data), length=len(data), content_type=content_type
        )
        return f"s3://{self.bucket}/{key}"

    def get(self, url: str) -> StoredObject:
        from minio.error import S3Error

        scheme, bucket, key = parse_url(url)
        if scheme != "s3":
            raise ValueError(f"MinioStorage cannot read {url!r}")
        try:
            response = self.client.get_object(bucket, key)
        except S3Error as exc:
            if exc.code in {"NoSuchKey", "NoSuchBucket"}:
                raise RecordingNotFoundError(url) from exc
            raise
        try:
            data = response.read()
            content_type = response.headers.get("Content-Type") or WAV_CONTENT_TYPE
        finally:
            response.close()
            response.release_conn()
        return StoredObject(data, content_type)


def get_storage() -> RecordingStorage:
    if settings.MINIO_ENDPOINT:
        return MinioStorage(
            settings.MINIO_ENDPOINT,
            settings.MINIO_ACCESS_KEY,
            settings.MINIO_SECRET_KEY,
            settings.RECORDINGS_BUCKET,
            settings.MINIO_SECURE,
        )
    return LocalStorage(settings.RECORDINGS_LOCAL_DIR)
