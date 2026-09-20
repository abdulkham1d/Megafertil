"""Session authentication for the CRM UI API (`/api/ui/*`).

The React UI logs in with the Django session (same origin through the Vite proxy or
nginx), so the browser's cookie is the credential and every unsafe request carries the
CSRF token (`X-CSRFToken`, read from the `csrftoken` cookie). Roles are Django groups
(core.roles); a session without a role is refused everywhere.
"""

from __future__ import annotations

from django.http import HttpRequest
from ninja.errors import HttpError
from ninja.security import SessionAuth

from core.roles import role_of

# UI-facing permission flags -> Django permission labels. The UI only uses them to show
# or hide controls; every endpoint checks the Django permission itself.
PERMISSION_FLAGS: dict[str, str] = {
    "kb_view": "kb.view_kbentry",
    "kb_draft_uz": "kb.draft_uz_kbentry",
    "kb_approve_uz": "kb.approve_uz_kbentry",
    "kb_approve": "kb.approve_kbentry",
    "calls_view": "calls.view_call",
}


class UiSessionAuth(SessionAuth):
    """Django session + CSRF (inherited) + a role. 401 without a session, 403 without
    a role."""

    def authenticate(self, request: HttpRequest, key):
        user = super().authenticate(request, key)
        if user is None:
            return None
        if role_of(user) is None:
            raise HttpError(403, "this account has no CRM role")
        return user


def permissions_of(user) -> dict[str, bool]:
    return {flag: user.has_perm(label) for flag, label in PERMISSION_FLAGS.items()}


def me_payload(user) -> dict:
    return {
        "authenticated": True,
        "username": user.get_username(),
        "role": role_of(user),
        "permissions": permissions_of(user),
    }


def require_perm(request: HttpRequest, label: str) -> None:
    if not request.user.has_perm(label):
        raise HttpError(403, f"missing permission {label}")
