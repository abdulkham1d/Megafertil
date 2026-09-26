"""Logins and logouts in the administrator action log (TZ §21). The admin and the CRM UI
(`/api/ui/auth/*`) both go through django.contrib.auth.login / logout, so one pair of
receivers covers both. The row is logged against the User object and carries only the
code: never the password, the client IP or the user agent."""

from __future__ import annotations

from core.audit import LOGIN, LOGOUT, log_action


def log_login(sender, request, user, **kwargs) -> None:
    log_action(user, user, LOGIN)


def log_logout(sender, request, user, **kwargs) -> None:
    # an anonymous session logging out sends user=None; log_action skips it
    log_action(user, user, LOGOUT)
