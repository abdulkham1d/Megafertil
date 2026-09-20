"""`/api/ui/auth/*` — login, logout and "who am I" for the CRM UI."""

from __future__ import annotations

from django.contrib.auth import authenticate, login, logout
from django.http import HttpRequest
from django.middleware.csrf import get_token
from ninja import Router, Schema, Status
from ninja.errors import HttpError
from ninja.utils import check_csrf
from pydantic import Field

from core.roles import role_of
from core.ui_auth import me_payload

router = Router(tags=["auth"])


class LoginIn(Schema):
    username: str = Field(min_length=1, max_length=150)
    password: str = Field(min_length=1, max_length=256)


class MeOut(Schema):
    authenticated: bool
    username: str | None = None
    role: str | None = None
    permissions: dict[str, bool] | None = None


@router.get(
    "/me",
    response=MeOut,
    auth=None,
    exclude_none=True,
    summary="Current session (sets the CSRF cookie)",
)
def api_me(request: HttpRequest):
    get_token(request)  # makes Django set `csrftoken` on the response
    user = request.user
    if user.is_authenticated and role_of(user) is not None:
        return me_payload(user)
    return {"authenticated": False}


@router.post("/login", response=MeOut, auth=None, summary="Log in with username and password")
def api_login(request: HttpRequest, payload: LoginIn):
    forbidden = check_csrf(request)  # login is CSRF-protected like Django's own view
    if forbidden is not None:
        raise HttpError(403, "CSRF check failed")
    user = authenticate(request, username=payload.username, password=payload.password)
    if user is None:
        raise HttpError(401, "invalid credentials")
    if role_of(user) is None:
        raise HttpError(403, "this account has no CRM role")
    login(request, user)
    return me_payload(user)


@router.post("/logout", response={204: None}, summary="End the session")
def api_logout(request: HttpRequest):
    logout(request)
    return Status(204, None)
