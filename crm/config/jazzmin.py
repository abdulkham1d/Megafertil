"""django-jazzmin (AdminLTE) skin for the Django admin — owner request 2026-09-20.
Look and navigation only: no admin behaviour, permission or template logic lives here.
Labels go through gettext so the Russian catalogue (crm/locale/ru) applies."""

from __future__ import annotations

from django.utils.translation import gettext_lazy as _

JAZZMIN_SETTINGS = {
    "site_title": "Mega Fertil CRM",
    "site_header": "Mega Fertil CRM",
    "site_brand": "Mega Fertil CRM",
    "site_logo": "core/logo.svg",  # the site favicon, copied from web/public/favicon.svg
    "login_logo": "core/logo.svg",
    "site_icon": "core/logo.svg",
    "site_logo_classes": "",
    "welcome_sign": _("Mega Fertil CRM — leads, calls, knowledge base, website"),
    "copyright": "Perfect Pharma",
    "search_model": ["leads.Lead", "kb.KBEntry"],
    "show_sidebar": True,
    # light / dark switch in the navbar (the bootswatch theme picker in the same menu is
    # hidden in core/admin.css — one skin, two colour schemes)
    "show_theme_chooser": True,
    "navigation_expanded": True,
    "show_ui_builder": False,
    "changeform_format": "single",
    "related_modal_active": False,
    "hide_apps": [],
    # turns are read from the call page; tokens are issued from the shell; funnel events
    # are read as the "Funnel" report (custom_links below), not row by row
    "hide_models": ["calls.Turn", "core.ServiceToken", "website.FunnelEvent"],
    "order_with_respect_to": [
        "leads",
        "website",
        "website.Order",
        "website.TestSubmission",
        "website.FunnelEvent",
        "website.Visit",
        "website.SiteSettings",
        "website.Product",
        "website.ProductSection",
        "website.ProductVariant",
        "website.FAQ",
        "website.Article",
        "website.Review",
        "website.TestDefinition",
        "calls",
        "escalations",
        "kb",
        "auth",
        "core",
    ],
    "topmenu_links": [
        {"name": _("Home"), "url": "admin:index"},
        {
            "name": _("Leads"),
            "url": "admin:leads_lead_changelist",
            "permissions": ["leads.view_lead"],
        },
        {
            "name": _("Orders"),
            "url": "admin:website_order_changelist",
            "permissions": ["website.view_order"],
        },
        {
            "name": _("Funnel"),
            "url": "admin:website_funnelevent_changelist",
            "permissions": ["website.view_funnelevent"],
        },
        {"name": _("Escalations"), "url": "admin:escalations_escalation_changelist"},
    ],
    "custom_links": {
        "website": [
            {
                "name": _("Funnel"),
                "url": "admin:website_funnelevent_changelist",
                "icon": "fas fa-filter",
                "permissions": ["website.view_funnelevent"],
            }
        ]
    },
    "icons": {
        "auth": "fas fa-users-cog",
        "auth.user": "fas fa-user",
        "auth.Group": "fas fa-users",
        "core.ServiceToken": "fas fa-key",
        "leads.Lead": "fas fa-address-book",
        "calls.Call": "fas fa-phone",
        "calls.Turn": "fas fa-comment-dots",
        "calls.OutboundTask": "fas fa-phone-volume",
        "escalations.Escalation": "fas fa-exclamation-triangle",
        "kb.KBEntry": "fas fa-book-medical",
        "website.SiteSettings": "fas fa-cog",
        "website.Product": "fas fa-capsules",
        "website.ProductSection": "fas fa-align-left",
        "website.ProductVariant": "fas fa-box",
        "website.FAQ": "fas fa-question-circle",
        "website.Article": "fas fa-newspaper",
        "website.Review": "fas fa-star",
        "website.TestDefinition": "fas fa-clipboard-list",
        "website.TestSubmission": "fas fa-clipboard-check",
        "website.Order": "fas fa-shopping-cart",
        "website.Visit": "fas fa-route",
        "website.FunnelEvent": "fas fa-filter",
    },
    "default_icon_parents": "fas fa-folder",
    "default_icon_children": "fas fa-circle",
    "custom_css": "core/admin.css",  # colour lock: indigo primary (design iteration 2026-09-21)
    "custom_js": "core/admin.js",  # the Color Scheme select shows "auto" when nothing was chosen
}

JAZZMIN_UI_TWEAKS = {
    "theme": "flatly",
    # follow the operating system until the user picks Light or Dark in the navbar menu
    # (jazzmin stores the choice in localStorage and sets data-bs-theme before paint)
    "default_theme_mode": "auto",
    "navbar": "navbar-white navbar-light",
    "brand_colour": "navbar-indigo",
    "accent": "accent-indigo",
    "sidebar": "sidebar-dark-indigo",
    "sidebar_nav_child_indent": True,
    "sidebar_nav_compact_style": True,
    "sidebar_fixed": True,
    "navbar_fixed": True,
    "footer_fixed": False,
    "actions_sticky_top": True,
    # one accent (skill §4.2 colour lock): "add" and "change" are both indigo, only
    # destructive actions keep red
    "button_classes": {
        "primary": "btn-primary",
        "secondary": "btn-outline-primary",
        "info": "btn-outline-primary",
        "warning": "btn-outline-primary",
        "danger": "btn-danger",
        "success": "btn-primary",
    },
}
