"""ProductBlock — the product storytelling blocks (mechanism, components, comparison,
audience, course, safety). Data with an approval gate, text verbatim from the KB,
never approved automatically for the two blocks the client must decide on."""

from __future__ import annotations

from io import StringIO

import pytest
from django.core.management import call_command
from django.test import Client
from django.urls import reverse

from kb.models import KBEntry, UzStatus
from website.management.commands.seed_website_demo import (
    BLOCK_SOURCES,
    FAQ_SOURCES,
    NEVER_APPROVE_BLOCKS,
    SECTION_SOURCES,
)
from website.models import BlockKind, Product, ProductBlock

pytestmark = pytest.mark.django_db

BASE = "/api/public"


def all_numbers() -> set[int]:
    numbers = {n for nums in SECTION_SOURCES.values() for n in nums} | set(FAQ_SOURCES)
    for spec in BLOCK_SOURCES:
        numbers |= set(spec["sources"])
    return numbers


@pytest.fixture
def kb_entries() -> dict[int, KBEntry]:
    rows = {}
    for n in sorted(all_numbers()):
        rows[n] = KBEntry.objects.create(
            number=n, section="s", question_ru=f"Вопрос {n}?", answer_ru=f"Ответ {n}."
        )
    e = rows[124]  # CoQ10: an approved Uzbek answer
    e.question_uz = "Savol 124?"
    e.answer_uz = "Javob 124."
    e.uz_status = UzStatus.APPROVED
    e.save()
    return rows


def run(*args: str) -> str:
    out = StringIO()
    call_command("seed_website_demo", *args, stdout=out, stderr=out)
    return out.getvalue()


# ---- model -----------------------------------------------------------------------------


def test_block_gate_and_language_fallback(admin_user):
    block = ProductBlock.objects.create(
        product=Product.main(),
        kind=BlockKind.MECHANISM,
        slug="capsules",
        title_ru="Три капсулы",
        text_ru="Утро, утро, вечер.",
        source_kb=[72, 213],
    )
    assert block.approved is False and block.approved_by is None
    assert block.text("uz") == "Утро, утро, вечер."  # no Uzbek text: Russian fallback
    assert block.title("uz") == "Три капсулы"
    block.approve(admin_user)
    block.refresh_from_db()
    assert block.approved and block.approved_by == admin_user and block.approved_at
    assert ProductBlock.objects.approved().count() == 1
    block.active = False
    block.save()
    assert ProductBlock.objects.approved().count() == 0


# ---- seed -------------------------------------------------------------------------------


def test_seed_blocks_are_verbatim_kb_with_sources(kb_entries):
    run("--approve")
    blocks = {b.slug: b for b in ProductBlock.objects.all()}
    assert len(blocks) == len(BLOCK_SOURCES)
    capsules = blocks["capsules"]
    assert capsules.kind == BlockKind.MECHANISM
    # fragment answers (QUESTION_LEAD) keep their KB question as the lead-in
    assert capsules.text_ru == "Ответ 72.\n\nВопрос 213? Ответ 213."
    assert capsules.source_kb == [72, 213]
    coq10 = blocks["coq10"]
    assert coq10.kind == BlockKind.COMPONENT
    assert coq10.text_ru == "Ответ 124." and coq10.text_uz == "Javob 124."  # approved uz
    quatrefolic = blocks["quatrefolic"]
    assert quatrefolic.text_uz == ""  # one paragraph without Uzbek: no mixing
    assert [b.kind for b in ProductBlock.objects.order_by("order", "id")][:2] == [
        BlockKind.MECHANISM,
        BlockKind.MECHANISM,
    ]


def test_seed_never_approves_the_client_decisions(kb_entries):
    out = run("--approve")
    for slug in NEVER_APPROVE_BLOCKS:
        block = ProductBlock.objects.get(slug=slug)
        assert block.approved is False, slug
        assert block.review_note, slug
        assert slug in out
    assert ProductBlock.objects.filter(approved=True).count() == len(BLOCK_SOURCES) - len(
        NEVER_APPROVE_BLOCKS
    )
    run("--approve")  # idempotent
    assert ProductBlock.objects.count() == len(BLOCK_SOURCES)


def test_seed_without_approve_publishes_nothing(kb_entries):
    run()
    assert ProductBlock.objects.count() == len(BLOCK_SOURCES)
    assert not ProductBlock.objects.filter(approved=True).exists()


# ---- public API ---------------------------------------------------------------------------


def test_public_product_returns_only_approved_active_blocks(admin_user):
    product = Product.main()
    shown = ProductBlock.objects.create(
        product=product,
        kind=BlockKind.COMPONENT,
        slug="zinc",
        title_ru="Цинк",
        title_uz="Rux",
        text_ru="Роль цинка.",
        text_uz="Ruxning roli.",
        source_kb=[151],
        order=2,
    )
    shown.approve(admin_user)
    first = ProductBlock.objects.create(
        product=product,
        kind=BlockKind.MECHANISM,
        slug="capsules",
        title_ru="Капсулы",
        text_ru="Три капсулы.",
        source_kb=[72],
        order=1,
    )
    first.approve(admin_user)
    ProductBlock.objects.create(
        product=product, kind=BlockKind.COURSE, slug="dose", title_ru="Доза", text_ru="?", order=0
    )
    inactive = ProductBlock.objects.create(
        product=product, kind=BlockKind.SAFETY, slug="old", title_ru="x", text_ru="x", active=False
    )
    inactive.approve(admin_user)
    body = Client().get(f"{BASE}/content/product?lang=ru").json()
    assert [b["slug"] for b in body["blocks"]] == ["capsules", "zinc"]
    # Uzbek pages never fall back to Russian (owner, 2026-10-02): "capsules" has no Uzbek
    # text, so it is left out of the Uzbek page instead of being shown in Russian.
    body = Client().get(f"{BASE}/content/product?lang=uz").json()
    assert body["blocks"] == [
        {
            "kind": "component",
            "slug": "zinc",
            "title": "Rux",
            "text": "Ruxning roli.",
            "source_kb": [151],
        }
    ]


# ---- admin --------------------------------------------------------------------------------


def test_only_admin_approves_blocks(consultant_client, admin_client, admin_user):
    block = ProductBlock.objects.create(
        product=Product.main(), kind=BlockKind.SAFETY, slug="s", title_ru="t", text_ru="x"
    )
    url = reverse("admin:website_productblock_changelist")
    consultant_client.post(url, {"action": "approve", "_selected_action": [block.pk]}, follow=True)
    assert ProductBlock.objects.get(pk=block.pk).approved is False
    assert consultant_client.get(url).status_code == 200  # consultants may look
    r = admin_client.post(url, {"action": "approve", "_selected_action": [block.pk]}, follow=True)
    assert r.status_code == 200
    block.refresh_from_db()
    assert block.approved and block.approved_by == admin_user


# ---- review follow-ups (2026-09-20) --------------------------------------------------------


def test_seed_aborts_on_a_flagged_source(kb_entries):
    e = kb_entries[124]
    e.needs_review = True
    e.save()
    out = run("--approve")
    assert "not speakable" in out and "124" in out
    assert not ProductBlock.objects.exists()


def test_rerun_keeps_admin_approval_but_a_text_change_voids_it(kb_entries, admin_user):
    run()
    block = ProductBlock.objects.get(slug="zinc")
    block.review_note = "reviewer note"
    block.save()
    block.approve(admin_user)
    run()  # rerun without --approve: approval and the note survive
    block.refresh_from_db()
    assert block.approved and block.approved_by == admin_user
    assert block.review_note == "reviewer note"
    e = kb_entries[151]
    e.answer_ru = "Новый текст."
    e.save()
    out = run("--approve")
    block.refresh_from_db()
    assert block.text_ru == "Новый текст."
    assert block.approved is False and block.approved_by is None
    assert "approval voided" in out


def test_uz_text_is_served_when_present(admin_user):
    block = ProductBlock.objects.create(
        product=Product.main(),
        kind=BlockKind.COMPONENT,
        slug="coq10",
        title_ru="Коэнзим Q10",
        title_uz="Koenzim Q10",
        text_ru="Русский.",
        text_uz="O‘zbekcha.",
        source_kb=[124],
    )
    block.approve(admin_user)
    body = Client().get(f"{BASE}/content/product?lang=uz").json()
    assert body["blocks"][0]["title"] == "Koenzim Q10" and body["blocks"][0]["text"] == "O‘zbekcha."


def test_source_kb_is_validated_and_serialised_defensively(admin_user):
    from django.core.exceptions import ValidationError

    block = ProductBlock(
        product=Product.main(), kind=BlockKind.SAFETY, slug="s", title_ru="t", text_ru="x"
    )
    block.source_kb = ["Q1", 2]
    with pytest.raises(ValidationError):
        block.full_clean()
    block.source_kb = [616]
    block.full_clean()
    block.save()
    block.approve(admin_user)
    ProductBlock.objects.filter(pk=block.pk).update(source_kb=[616, "bad", 2.5])
    body = Client().get(f"{BASE}/content/product?lang=ru").json()
    assert body["blocks"][0]["source_kb"] == [616]


def test_change_form_hides_approved_from_non_approvers(consultant_user, admin_user, admin_client):
    from django.contrib.auth.models import Permission
    from django.test import Client as DjangoClient

    block = ProductBlock.objects.create(
        product=Product.main(), kind=BlockKind.SAFETY, slug="s", title_ru="t", text_ru="x"
    )
    consultant_user.user_permissions.add(Permission.objects.get(codename="change_productblock"))
    client = DjangoClient()
    client.force_login(consultant_user)
    url = reverse("admin:website_productblock_change", args=[block.pk])
    html = client.get(url).content.decode()
    assert 'name="approved"' not in html
    client.post(
        url,
        {
            "product": block.product_id,
            "kind": block.kind,
            "slug": block.slug,
            "order": 0,
            "active": "on",
            "source_kb": "[]",
            "review_note": "",
            "title_ru": "t",
            "text_ru": "x",
            "title_uz": "",
            "text_uz": "",
            "approved": "on",
            "_save": "Save",
        },
        follow=True,
    )
    assert ProductBlock.objects.get(pk=block.pk).approved is False
    assert 'name="approved"' in admin_client.get(url).content.decode()
