"""bootstrap_site: the owner's Uzbek approvals (decision of 2026-10-02) and the held items."""

from __future__ import annotations

import pytest

from kb.models import KBEntry, UzStatus
from website.management.commands.bootstrap_site import (
    HELD_BLOCKS,
    OWNER_APPROVED_UZ,
    approve_owner_uz,
    approve_site_texts,
)
from website.models import BlockKind, Product, ProductBlock

pytestmark = pytest.mark.django_db


def test_the_list_is_the_52_entries_of_the_decision():
    assert len(OWNER_APPROVED_UZ) == 52 == len(set(OWNER_APPROVED_UZ))


def test_only_listed_unflagged_entries_with_uzbek_text_are_approved(admin_user):
    listed, other, flagged, no_text = 9, 10, 65, 72
    for number in (listed, other, flagged, no_text):
        KBEntry.objects.create(
            number=number,
            section="s",
            question_ru="q",
            answer_ru="a",
            question_uz="savol" if number != no_text else "",
            answer_uz="javob" if number != no_text else "",
            needs_review=number == flagged,
        )
    assert approve_owner_uz(admin_user) == 1
    status = dict(KBEntry.objects.values_list("number", "uz_status"))
    assert status[listed] == UzStatus.APPROVED
    assert status[other] == UzStatus.MISSING or status[other] == UzStatus.DRAFT
    assert status[flagged] != UzStatus.APPROVED and status[no_text] != UzStatus.APPROVED
    assert approve_owner_uz(admin_user) == 0  # idempotent


def test_held_blocks_stay_unapproved(admin_user):
    product = Product.main()
    for slug in ("capsules", *HELD_BLOCKS):
        ProductBlock.objects.create(
            product=product, kind=BlockKind.MECHANISM, slug=slug, title_ru="t", text_ru="x"
        )
    blocks, _sections = approve_site_texts(admin_user)
    approved = set(ProductBlock.objects.filter(approved=True).values_list("slug", flat=True))
    assert blocks == 1 and approved == {"capsules"}
