"""Page-number pagination for the UI list endpoints.

Every list returns `{"items": [...], "total": n, "page": p, "page_size": s}` so the UI
renders one pager component for all of them.
"""

from __future__ import annotations

from django.db.models import QuerySet
from ninja import Schema
from pydantic import Field

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 200


class PageParams(Schema):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE)


def paginate(queryset: QuerySet, params: PageParams) -> dict:
    total = queryset.count()
    start = (params.page - 1) * params.page_size
    return {
        "items": list(queryset[start : start + params.page_size]),
        "total": total,
        "page": params.page,
        "page_size": params.page_size,
    }
