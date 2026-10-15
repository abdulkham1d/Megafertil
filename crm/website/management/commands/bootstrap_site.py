"""Load the website's content into an empty database, idempotently (a fresh hosted copy has
no shell to run the ingest commands by hand): the knowledge base from the client PDFs, the
Uzbek drafts, the product texts and FAQ, and the owner's approvals.

The approvals are the owner's own decision of 2026-10-02 ("approve all 52", docs/DECISIONS.md):
the Uzbek text of the listed KB entries, then the product blocks and sections built from them
(couples, dose and the usage section stay held for the client). Nothing here approves an
entry that needs review. The free test stays unapproved (the public site then shows the
callback form until the client approves it in the admin).

    manage.py bootstrap_site        # run by the entrypoint when DJANGO_BOOTSTRAP_SITE=1
"""

from __future__ import annotations

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand

from core.audit import log_action
from kb.models import KBEntry, ReviewAction, UzStatus
from website.models import ProductBlock, ProductSection

# The 52 entries the owner approved in Uzbek on 2026-10-02 (FAQ and product page sources).
OWNER_APPROVED_UZ = (
    3, 4, 5, 9, 11, 14, 16, 72, 79, 122, 123, 124, 125, 128, 129, 130, 131, 137, 146, 149,
    151, 153, 155, 157, 161, 162, 163, 166, 167, 168, 169, 174, 175, 179, 213, 223, 224,
    226, 230, 235, 239, 451, 505, 512, 513, 616, 617, 618, 619, 620, 622, 623,
)  # fmt: skip
HELD_BLOCKS = {"couples", "dose"}
HELD_SECTIONS = {"usage"}


def approve_owner_uz(user) -> int:
    """Approve the Uzbek text of the listed entries that have one and are not flagged."""
    done = 0
    for entry in KBEntry.objects.filter(number__in=OWNER_APPROVED_UZ, needs_review=False):
        if entry.uz_status == UzStatus.APPROVED:
            continue
        if entry.approve_uz(user):
            log_action(user, entry, ReviewAction.APPROVE_UZ.value)
            done += 1
    return done


def approve_site_texts(user) -> tuple[int, int]:
    """Re-approve the blocks and sections the seed voided when it filled the Uzbek text."""
    blocks = sections = 0
    for block in ProductBlock.objects.filter(approved=False, active=True).exclude(
        slug__in=HELD_BLOCKS
    ):
        block.approve(user)
        log_action(user, block, "approve")
        blocks += 1
    for section in ProductSection.objects.filter(approved=False).exclude(key__in=HELD_SECTIONS):
        section.approve(user)
        log_action(user, section, "approve")
        sections += 1
    return blocks, sections


class Command(BaseCommand):
    help = "Load the website content (KB, texts, FAQ) and the owner's approvals; idempotent."

    def handle(self, *args, **options):
        user = get_user_model().objects.filter(username="admin").first()
        if not KBEntry.objects.exists():
            call_command("ingest_kb", stdout=self.stdout)
            call_command("ingest_kb_uz", stdout=self.stdout)
        uz = approve_owner_uz(user)
        call_command("seed_website_demo", "--approve", stdout=self.stdout)
        blocks, sections = approve_site_texts(user)
        self.stdout.write(
            f"bootstrap_site: {uz} Uzbek texts, {blocks} blocks and {sections} sections approved"
        )
