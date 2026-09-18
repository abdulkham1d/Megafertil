"""Internal API root. Every endpoint requires a service token (core.auth)."""

from django.conf import settings
from ninja import NinjaAPI

from calls.api import router as calls_router
from core.auth import ServiceTokenAuth
from kb.api import router as kb_router
from leads.api import router as leads_router

api = NinjaAPI(
    title="Mega Fertil CRM — internal API",
    version="1.0",
    description="Used by the agent worker (calls) and, later, the landing page backend (leads).",
    auth=ServiceTokenAuth(),
    urls_namespace="api",
    docs_url="/docs" if settings.DEBUG else None,
)
api.add_router("/calls", calls_router)
api.add_router("/leads", leads_router)
api.add_router("/kb", kb_router)
