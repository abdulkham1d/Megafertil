from __future__ import annotations

import pytest

from core.storage import MinioMediaStorage


@pytest.mark.parametrize(("name", "expected"), [("a.webp", "image/webp"), ("a.avif", "image/avif")])
def test_modern_image_types_are_known(name, expected):
    """The slim image and Windows Python have no .webp/.avif entry; core registers them so
    uploads and the /media view send the right Content-Type."""
    import mimetypes

    assert mimetypes.guess_type(name)[0] == expected


def test_media_urls_point_at_the_media_view(settings):
    settings.MEDIA_URL = "/media/"
    assert MinioMediaStorage(bucket="site-media").url("img/a.webp") == "/media/img/a.webp"
