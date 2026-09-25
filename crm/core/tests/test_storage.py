from __future__ import annotations

from datetime import UTC, datetime

import pytest

from core.storage import (
    LocalStorage,
    RecordingNotFoundError,
    get_storage,
    parse_url,
    recording_key,
)


def test_recording_key():
    assert recording_key(42, datetime(2026, 9, 18, tzinfo=UTC)) == "calls/2026/09/18/42.wav"
    assert recording_key(1, datetime(2026, 1, 2, tzinfo=UTC), "mp3").endswith("1.mp3")


def test_parse_url():
    assert parse_url("s3://recordings/calls/2026/09/18/1.wav") == (
        "s3",
        "recordings",
        "calls/2026/09/18/1.wav",
    )
    assert parse_url("local://calls/1.wav") == ("local", "", "calls/1.wav")
    with pytest.raises(ValueError):
        parse_url("http://x/y")


def test_local_storage_round_trip(tmp_path):
    storage = LocalStorage(tmp_path)
    url = storage.put("calls/1.wav", b"RIFF....", "audio/wav")
    assert url == "local://calls/1.wav"
    obj = storage.get(url)
    assert obj.data == b"RIFF...." and obj.content_type == "audio/wav"


def test_local_storage_missing_and_escape(tmp_path):
    storage = LocalStorage(tmp_path)
    with pytest.raises(RecordingNotFoundError):
        storage.get("local://nope.wav")
    with pytest.raises(ValueError):
        storage.put("../escape.wav", b"x")
    with pytest.raises(ValueError):
        storage.get("s3://bucket/key")


def test_get_storage_local_by_default(local_recordings):
    assert isinstance(get_storage(), LocalStorage)


def test_get_storage_minio_when_configured(settings):
    settings.MINIO_ENDPOINT = "minio:9000"
    settings.MINIO_ACCESS_KEY = "a"
    settings.MINIO_SECRET_KEY = "b"
    storage = get_storage()
    assert type(storage).__name__ == "MinioStorage" and storage.bucket == settings.RECORDINGS_BUCKET


@pytest.mark.parametrize(("name", "expected"), [("a.webp", "image/webp"), ("a.avif", "image/avif")])
def test_modern_image_types_are_known(name, expected):
    """The slim image and Windows Python have no .webp/.avif entry; core registers them so
    uploads and the /media view send the right Content-Type."""
    import mimetypes

    assert mimetypes.guess_type(name)[0] == expected
