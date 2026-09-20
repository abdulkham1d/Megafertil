"""CRM UI API root (`/api/ui/`): Django-session authenticated, CSRF-protected, used by
the React UI in crm-ui/. The service-token API for the agent worker stays in api.py."""

from django.conf import settings
from ninja import NinjaAPI

from calls.ui_api import router as calls_router
from core.ui_api import router as auth_router
from core.ui_auth import UiSessionAuth
from kb.ui_api import router as kb_router
from leads.ui_api import router as leads_router

ui_api = NinjaAPI(
    title="Mega Fertil CRM — UI API",
    version="1.0",
    description="Session-authenticated API behind the consultant UI (crm-ui/).",
    auth=UiSessionAuth(),
    urls_namespace="ui",
    docs_url="/docs" if settings.DEBUG else None,
)
ui_api.add_router("/auth", auth_router)
ui_api.add_router("/kb", kb_router)
ui_api.add_router("/calls", calls_router)
ui_api.add_router("/leads", leads_router)
