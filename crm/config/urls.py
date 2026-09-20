"""URL map: the Ninja API at /api/ serves the agent worker (service token), /api/ui/
serves the React CRM UI (session), and the Django admin stays as the back office."""

from django.contrib import admin
from django.urls import include, path

from config.api import api
from config.public_api import public_api
from config.ui_api import ui_api
from core.views import media

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/ui/", ui_api.urls),
    path("api/public/", public_api.urls),
    path("api/", api.urls),
    path("calls/", include("calls.urls")),
    path("media/<path:path>", media, name="media"),
]
