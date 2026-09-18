"""URL map: Django admin is the CRM UI; the Ninja API serves the agent worker."""

from django.contrib import admin
from django.urls import include, path

from config.api import api

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", api.urls),
    path("calls/", include("calls.urls")),
]
