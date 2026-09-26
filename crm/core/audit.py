"""Administrator action log (TZ §21) on Django's own `LogEntry`, kept in our database
(rule 12: no third-party audit service).

Django already logs the admin's add, change and delete forms. It does not log bulk
admin actions, the CRM UI write endpoints or logins, so those call `log_action` here
(logins and logouts through core.signals). The message is a stable code (`login`,
`approve_ru`, `mark_paid`, ...) that tests and searches can match; the log page shows
it in Russian through MESSAGE_LABELS. The object is identified by its content type and
id, so a code never needs to repeat what was changed.

Phone numbers are masked in what we store and in what the log page shows (Order and
Escalation reprs carry one), so the log never becomes a second copy of the contacts.
"""

from __future__ import annotations

import re

from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.contrib.contenttypes.models import ContentType
from django.utils.functional import Promise
from django.utils.text import capfirst
from django.utils.translation import gettext_lazy as _

LOGIN = "login"
LOGOUT = "logout"

# Codes -> what the log page shows. The KB codes are kb.ReviewAction's values, shared by
# the admin actions and the CRM UI; the others are the admin action names.
MESSAGE_LABELS: dict[str, Promise] = {
    LOGIN: _("Logged in"),
    LOGOUT: _("Logged out"),
    "approve_ru": _("Russian text approved"),
    "approve_uz": _("Uzbek text approved"),
    "save_uz_draft": _("Uzbek draft saved"),
    "clear_needs_review": _("Review flag cleared"),
    "approve": _("Approved"),
    "verify": _("Review verified"),
    "mark_confirmed": _("Order confirmed"),
    "mark_paid": _("Order paid"),
    "mark_delivered": _("Order delivered"),
    "assign_to_me": _("Assigned to themselves"),
    "mark_resolved": _("Escalation resolved"),
}

MASK = "***"
# Nine or more digits with up to two separators between them: +998 (90) 123-45-67,
# 901234567. Short numbers (Q65, MF-180, #12) are left alone.
_PHONE = re.compile(r"\+?\d(?:[\s\-().]{0,2}\d){8,}")

_FLAGS = (ADDITION, CHANGE, DELETION)


def mask_phones(text: str) -> str:
    return _PHONE.sub(MASK, text)


def message_label(code: str) -> Promise | None:
    return MESSAGE_LABELS.get(code)


def describe(entry: LogEntry) -> str:
    """The log page's message column: the label of a known code, otherwise Django's own
    change message (the admin forms), with phone numbers masked. The KB labels are
    shared with the entry page, where they are lowercase, hence capfirst."""
    label = message_label(entry.change_message)
    if label is not None:
        return capfirst(str(label))
    return mask_phones(entry.get_change_message())


def log_action(user, obj, message: str, flag: int = CHANGE) -> LogEntry | None:
    """Write one LogEntry: `user` did `message` to `obj`. Returns None and writes
    nothing for a missing or anonymous user (LogEntry.user is required)."""
    if flag not in _FLAGS:
        raise ValueError(f"unknown LogEntry flag {flag!r}")
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    content_type = ContentType.objects.get_for_model(obj, for_concrete_model=False)
    return LogEntry.objects.create(
        user_id=user.pk,
        content_type_id=content_type.pk,
        object_id=str(obj.pk),
        object_repr=mask_phones(str(obj))[:200],
        action_flag=flag,
        change_message=mask_phones(message),
    )
