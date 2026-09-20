"""Public API root (`/api/public/`): the website's unauthenticated endpoints. Nothing
here needs a session or a token; writes are rate-limited (website/security.py). The
website container proxies only this prefix to the CRM."""

from django.conf import settings
from ninja import NinjaAPI

from website.public_content import router as content_router
from website.public_forms import router as forms_router

public_api = NinjaAPI(
    title="Mega Fertil — public website API",
    version="1.0",
    description="Content, the free test, orders, funnel events and callback requests.",
    auth=None,
    urls_namespace="public",
    docs_url="/docs" if settings.DEBUG else None,
)
public_api.add_router("/content", content_router)
public_api.add_router("", forms_router)
