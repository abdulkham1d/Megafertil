"""Public media files (website uploads): streamed from the default storage so that the
website container can proxy /media/* without knowing about MinIO."""

from __future__ import annotations

import mimetypes

from django.core.files.storage import default_storage
from django.http import FileResponse, Http404, HttpRequest, HttpResponse
from django.views.decorators.http import require_GET

from core.storage import MinioMediaStorage, RecordingNotFoundError


@require_GET
def media(request: HttpRequest, path: str) -> HttpResponse:
    if ".." in path or path.startswith("/"):
        raise Http404
    storage = default_storage
    if isinstance(storage, MinioMediaStorage):
        try:
            obj = storage.get_object(path)
        except RecordingNotFoundError as exc:
            raise Http404 from exc
        response = HttpResponse(obj.data, content_type=obj.content_type)
    else:
        if not storage.exists(path):
            raise Http404
        content_type = mimetypes.guess_type(path)[0] or "application/octet-stream"
        response = FileResponse(storage.open(path, "rb"), content_type=content_type)
    response["Cache-Control"] = "public, max-age=86400"
    return response
