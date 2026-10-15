"""URL map: the Django admin is the back office, /api/public/ serves the website
(rate-limited, no credentials), /media/ serves uploaded site media."""

from django.contrib import admin
from django.urls import path

from config.public_api import public_api
from core.views import media

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/public/", public_api.urls),
    path("media/<path:path>", media, name="media"),
]
