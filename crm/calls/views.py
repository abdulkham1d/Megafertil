"""Streams a call recording to the admin's audio player, behind the admin login.

Supports HTTP Range requests so the browser can seek. Recordings are short enough to
hold in memory (a 10-minute 16 kHz mono WAV is ~19 MB).
"""

from __future__ import annotations

import re

from django.contrib.admin.views.decorators import staff_member_required
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET

from calls.models import Call
from core.storage import RecordingNotFoundError, get_storage

_RANGE_RE = re.compile(r"^bytes=(\d*)-(\d*)$")


def parse_range(header: str | None, size: int) -> tuple[int, int] | None:
    """-> (start, end) inclusive, or None for a full response."""
    if not header:
        return None
    m = _RANGE_RE.match(header.strip())
    if not m or size == 0:
        return None
    start_s, end_s = m.groups()
    if start_s == "" and end_s == "":
        return None
    if start_s == "":  # suffix range: last N bytes
        length = min(int(end_s), size)
        return size - length, size - 1
    start = int(start_s)
    end = min(int(end_s), size - 1) if end_s else size - 1
    if start > end or start >= size:
        return None
    return start, end


def range_response(request: HttpRequest, data: bytes, content_type: str) -> HttpResponse:
    rng = parse_range(request.META.get("HTTP_RANGE"), len(data))
    if rng is None:
        response = HttpResponse(data, content_type=content_type)
    else:
        start, end = rng
        response = HttpResponse(data[start : end + 1], content_type=content_type, status=206)
        response["Content-Range"] = f"bytes {start}-{end}/{len(data)}"
    response["Accept-Ranges"] = "bytes"
    response["Content-Length"] = str(len(response.content))
    response["Content-Disposition"] = "inline"
    response["Cache-Control"] = "private, no-store"
    return response


@require_GET
@staff_member_required
def recording(request: HttpRequest, call_id: int) -> HttpResponse:
    if not request.user.has_perm("calls.view_call"):
        raise PermissionDenied
    call = get_object_or_404(Call, pk=call_id)
    if not call.recording_url:
        raise Http404("no recording")
    try:
        obj = get_storage().get(call.recording_url)
    except RecordingNotFoundError as exc:
        raise Http404("recording missing from storage") from exc
    return range_response(request, obj.data, obj.content_type)
