"""The funnel report's period buttons (review at 390px, 2026-09-25): the grey outline
buttons were 2.4:1 and the active one white on grey 2.6:1. They use the admin's indigo
(core/admin.css), filled for the period in force, which is also marked aria-current."""

from __future__ import annotations

import re

import pytest
from django.urls import reverse


def period_links(body: str) -> dict[str, str]:
    """period key -> the link's opening tag, from the report's period bar."""
    bar = body[body.index('class="funnel-periods"') :]
    bar = bar[: bar.index("</nav>")]
    return {
        m.group(2): m.group(0)
        for m in re.finditer(r'<a class="([^"]*)" href="\?period=([^"]+)"[^>]*>', bar)
    }


@pytest.mark.django_db
@pytest.mark.parametrize("period", ["today", "7d", "30d", "all"])
def test_the_active_period_is_a_filled_indigo_button(admin_client, period):
    body = admin_client.get(
        reverse("admin:website_funnelevent_changelist"), {"period": period}
    ).content.decode()
    links = period_links(body)
    assert set(links) == {"today", "7d", "30d", "all"}
    for key, tag in links.items():
        classes = re.search(r'class="([^"]*)"', tag).group(1).split()
        assert "btn-outline-secondary" not in classes
        if key == period:
            assert "btn-primary" in classes and 'aria-current="page"' in tag
        else:
            assert "btn-outline-primary" in classes and "aria-current" not in tag
