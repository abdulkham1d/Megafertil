"""Bearer-token authentication for the internal Ninja API."""

from __future__ import annotations

from django.http import HttpRequest
from ninja.security import HttpBearer

from core.models import ServiceToken


class ServiceTokenAuth(HttpBearer):
    def authenticate(self, request: HttpRequest, token: str) -> ServiceToken | None:
        return ServiceToken.authenticate(token)
