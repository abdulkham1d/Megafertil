"""Roles as Django groups.

admin       every permission (KB approval, user management included)
consultant  works leads, calls and escalations; reads the KB but cannot approve
            entries; no access to users/groups/tokens.

`ensure_roles` runs on every post_migrate signal (all apps), so by the last one every
permission exists and both groups are in their final state. Idempotent.
"""

from __future__ import annotations

import logging

from django.contrib.auth.models import Group, Permission

log = logging.getLogger(__name__)

ADMIN_GROUP = "admin"
CONSULTANT_GROUP = "consultant"

CONSULTANT_PERMISSIONS: tuple[str, ...] = (
    "leads.view_lead",
    "leads.add_lead",
    "leads.change_lead",
    "calls.view_call",
    "calls.change_call",
    "calls.view_turn",
    "calls.view_outboundtask",
    "calls.add_outboundtask",
    "calls.change_outboundtask",
    "kb.view_kbentry",
    "kb.draft_uz_kbentry",  # Uzbek drafts in the CRM UI; approval stays with admin
    "escalations.view_escalation",
    "escalations.change_escalation",
    # website (Phase 3b-2a): consultants work orders and see the funnel; content,
    # prices, review verification and the test definition stay with admin
    "website.view_order",
    "website.change_order",
    "website.view_testsubmission",
    "website.view_visit",
    "website.view_funnelevent",
    "website.view_product",
    "website.view_productsection",
    "website.view_productblock",
    "website.view_productvariant",
    "website.view_productmedia",
    "website.view_faq",
    "website.view_article",
    "website.view_review",
    "website.view_sitesettings",
    "website.view_testdefinition",
)


ROLE_ADMIN = "admin"
ROLE_CONSULTANT = "consultant"


def role_of(user) -> str | None:
    """The UI role of a user: superusers and members of the admin group are `admin`,
    members of the consultant group `consultant`, everyone else has no role (and no
    access to the CRM UI)."""
    if not getattr(user, "is_authenticated", False) or not user.is_active:
        return None
    if user.is_superuser:
        return ROLE_ADMIN
    names = set(user.groups.values_list("name", flat=True))
    if ADMIN_GROUP in names:
        return ROLE_ADMIN
    if CONSULTANT_GROUP in names:
        return ROLE_CONSULTANT
    return None


def _permissions(labels: tuple[str, ...]) -> list[Permission] | None:
    found: list[Permission] = []
    for label in labels:
        app_label, codename = label.split(".", 1)
        perm = Permission.objects.filter(
            content_type__app_label=app_label, codename=codename
        ).first()
        if perm is None:
            return None  # not created yet; a later post_migrate call will succeed
        found.append(perm)
    return found


def ensure_roles(**_kwargs) -> None:
    consultant_perms = _permissions(CONSULTANT_PERMISSIONS)
    if consultant_perms is None:
        return
    admin_group, _ = Group.objects.get_or_create(name=ADMIN_GROUP)
    admin_group.permissions.set(Permission.objects.all())
    consultant_group, _ = Group.objects.get_or_create(name=CONSULTANT_GROUP)
    consultant_group.permissions.set(consultant_perms)
    log.debug("roles ensured: %s, %s", ADMIN_GROUP, CONSULTANT_GROUP)
