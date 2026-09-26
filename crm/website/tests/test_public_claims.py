"""PUBLIC-CLAIMS (plans/megafertil-finish.md, wave 1), CLAUDE.md rule 7: no needs_review
entry (Q65, Q112, Q193, Q233, Q348, Q381, Q399) and no unapproved tier-3 claim reaches the
public site. Proved through the public API in uz and ru on the real KB (kb/entries.json),
seeded with `seed_website_demo --approve` and `seed_demo_content`, with every Uzbek text
approved: the worst case, where only the review flag stands between a claim and the page.

"Unapproved tier-3 claim" = a risk tier 3 entry without the client's KB sign-off
(`approved_at`). Q9 is the exception: it is the no-guarantee line rule 8 puts on every
product close, tier 3 only because the tier rule matches its "100% гарантии" stems.

The test normalises texts itself (case, whitespace, Uzbek apostrophes) and never uses the
gate under test to decide what counts as a leak.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from io import StringIO
from pathlib import Path

import pytest
from django.conf import settings as django_settings
from django.core.cache import cache
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from kb.models import KBEntry, RiskTier, UzStatus
from website import public_content, testing
from website.management.commands.seed_website_demo import FAQ_SOURCES, NEVER_APPROVE_BLOCKS
from website.models import (
    FAQ,
    Article,
    BlockKind,
    Product,
    ProductBlock,
    ProductSection,
    Review,
    SiteSettings,
    TestSubmission,
)

pytestmark = pytest.mark.django_db

BASE = "/api/public"
LANGS = ("uz", "ru")
REPO = Path(django_settings.BASE_DIR).parent
ENTRIES_JSON = REPO / "kb" / "entries.json"  # the ingest's offline copy of the 624 entries
WEB_I18N = REPO / "web" / "src" / "i18n"  # the figure strip copy (absent in the CRM image)

FLAGGED = frozenset({65, 112, 193, 233, 348, 381, 399})  # CLAUDE.md section 9
NO_GUARANTEE = 9  # rule 8
VERDICTS = {
    "RECOMMEND_PRODUCT",
    "ROUTE_DOCTOR_AND_PRODUCT",
    "ROUTE_ANDROLOGIST",
    "ROUTE_REPRODUCTOLOGIST",
    "ESCALATE_HUMAN",
}

# A complete path through the 15 questions (the product result); the outcome paths are
# single-answer changes to it, and the engine alone decides where each one lands.
BASE_ANSWERS = {
    "planning": "both",
    "age_female": "a30_34",
    "age_male": "a35_44",
    "months_trying": "m6_12",
    "previous_pregnancies": "none",
    "diagnoses": "none",
    "serious_disease": "no",
    "pregnant": "no",
    "tests_done": "sperm_us",
    "sperm_quality": "normal",
    "amh": "unknown",
    "under_care": "no",
    "ivf_planned": "no",
    "stress": "medium",
    "sleep": "h6_7",
}

_APOSTROPHES = re.compile("[‘’ʻʼ`']")


def norm(text: str) -> str:
    return " ".join(_APOSTROPHES.sub("'", text).casefold().split())


def strings(payload: object) -> Iterator[str]:
    """Every string in a JSON payload."""
    if isinstance(payload, str):
        yield payload
    elif isinstance(payload, dict):
        for value in payload.values():
            yield from strings(value)
    elif isinstance(payload, list):
        for value in payload:
            yield from strings(value)


def kept_off(kb: dict[int, KBEntry]) -> set[int]:
    """What rule 7 keeps off the site: flagged or inactive entries, and tier-3 claims the
    client has not approved (Q9 excepted, see the module docstring)."""
    return {
        n
        for n, e in kb.items()
        if not e.speakable
        or (e.risk_tier == RiskTier.CLINICAL and not e.approved and n != NO_GUARANTEE)
    }


def forbidden(kb: dict[int, KBEntry], numbers: set[int]) -> list[tuple[int, str]]:
    """The question and answer of each entry, both languages (the Uzbek draft included)."""
    fields = ("question_ru", "answer_ru", "question_uz", "answer_uz")
    return [
        (n, norm(getattr(kb[n], f))) for n in sorted(numbers) for f in fields if getattr(kb[n], f)
    ]


def leaks(payload: object, texts: list[tuple[int, str]]) -> list[int]:
    shown = [norm(s) for s in strings(payload)]
    return sorted({n for n, text in texts if any(text in s for s in shown)})


def refresh(kb: dict[int, KBEntry]) -> dict[int, KBEntry]:
    return {e.number: e for e in KBEntry.objects.all()} if kb else kb


def content(client: Client, lang: str) -> dict:
    """Everything `/api/public/content/*` serves in one language."""

    def get(path: str, **params) -> dict | list:
        response = client.get(f"{BASE}/content/{path}", {"lang": lang, **params})
        assert response.status_code == 200, (path, response.status_code)
        return response.json()

    articles = get("articles", page_size=50)
    return {
        "settings": get("settings"),
        "product": get("product"),
        "faq": get("faq"),
        "reviews": get("reviews"),
        "articles": articles,
        "article_pages": [get(f"articles/{a['slug']}") for a in articles["items"]],
    }


def finish(client: Client, answers: dict[str, str], lang: str) -> dict:
    sid = client.post(
        f"{BASE}/test/sessions",
        json.dumps({"lang": lang, "session_id": "claims-check"}),
        content_type="application/json",
    ).json()["id"]
    client.put(
        f"{BASE}/test/sessions/{sid}/answers",
        json.dumps({"answers": answers}),
        content_type="application/json",
    )
    return finish_session(client, sid, lang)


def finish_session(client: Client, sid: object, lang: str) -> dict:
    response = client.post(
        f"{BASE}/test/sessions/{sid}/finish",
        json.dumps({"lang": lang}),
        content_type="application/json",
    )
    assert response.status_code == 200, response.content
    return response.json()


def outcome_paths(definition: testing.Definition) -> dict[tuple[str, str | None], dict]:
    """One answer set per distinct (verdict, hard stop) among single-answer changes to two
    base paths (with and without tests done). The routing engine decides; this collects."""
    found: dict[tuple[str, str | None], dict] = {}
    for base in (BASE_ANSWERS, {**BASE_ANSWERS, "tests_done": "none"}):
        variants = [base] + [
            {**base, q.key: o.key} for q in definition.questions for o in q.options
        ]
        for answers in variants:
            outcome = testing.evaluate(definition, answers)
            found.setdefault((outcome.verdict, outcome.hard_stop_id), answers)
    return found


# ------------------------------------------------------------------ fixtures


@pytest.fixture(autouse=True)
def _isolation(settings, tmp_path):
    """Uploads to a temp folder (MinIO is never touched); no rate limit in the way."""
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
    settings.PUBLIC_RATE_LIMITS = {"write": (10_000, 600), "autosave": (10_000, 600)}
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def real_kb() -> dict[int, KBEntry]:
    """The 624 entries as ingested, every Uzbek text approved (flags and tiers untouched)."""
    if not ENTRIES_JSON.exists():
        pytest.skip(f"{ENTRIES_JSON} not present (run manage.py ingest_kb)")
    rows = json.loads(ENTRIES_JSON.read_text(encoding="utf-8"))
    KBEntry.objects.bulk_create(
        KBEntry(
            number=r["number"],
            section=r["section"][:120],
            question_ru=r["question_ru"],
            answer_ru=r["answer_ru"],
            question_uz=r.get("question_uz", ""),
            answer_uz=r.get("answer_uz", ""),
            risk_tier=r["risk_tier"],
            needs_review=r["needs_review"],
            active=r["active"],
            uz_status=UzStatus.APPROVED if r.get("answer_uz") else UzStatus.MISSING,
            uz_approved_at=timezone.now() if r.get("answer_uz") else None,
        )
        for r in rows
    )
    return {e.number: e for e in KBEntry.objects.all()}


@pytest.fixture
def site(real_kb, admin_user) -> dict[int, KBEntry]:
    out = StringIO()
    call_command("seed_website_demo", "--approve", stdout=out, stderr=out)
    assert "seeded:" in out.getvalue(), out.getvalue()
    call_command("seed_demo_content", stdout=StringIO())
    testing.seed_definition().approve(admin_user)
    return real_kb


# ------------------------------------------------------------------ the premise


def test_the_real_kb_flags_the_seven_and_has_their_uzbek_text(real_kb):
    assert {n for n, e in real_kb.items() if e.needs_review} == FLAGGED
    for n in FLAGGED:
        entry = real_kb[n]
        assert entry.uz_status == UzStatus.APPROVED and entry.answer_uz  # the worst case
        assert not entry.speakable_in("uz") and not entry.speakable_in("ru")
    # the unapproved tier-3 claims exist too (Q9 is the only one the site may show)
    assert len(kept_off(real_kb) - FLAGGED) > 20


# ------------------------------------------------------------------ content API


@pytest.mark.parametrize("lang", LANGS)
def test_seeded_content_carries_no_flagged_entry_and_no_unapproved_claim(site, lang):
    body = content(Client(), lang)
    assert leaks(body, forbidden(site, kept_off(site))) == []
    blocks = body["product"]["blocks"]
    assert not {n for b in blocks for n in b["source_kb"]} & kept_off(site)
    # not vacuous: the seeded KB text is served in this language
    approved = ProductBlock.objects.approved().values_list("slug", flat=True)
    assert {b["slug"] for b in blocks} == set(approved)
    assert not set(NEVER_APPROVE_BLOCKS) & {b["slug"] for b in blocks}
    assert len(blocks) == len(approved) > 15
    assert len(body["product"]["sections"]) == ProductSection.objects.filter(approved=True).count()
    assert len(body["faq"]) == len(FAQ_SOURCES) + 1  # + the seed_demo_content example
    q9 = getattr(site[NO_GUARANTEE], f"answer_{lang}")
    assert q9 in [f["answer"] for f in body["faq"]]  # the no-guarantee line is shown
    assert body["articles"]["total"] == 1 and len(body["reviews"]) == 1


@pytest.mark.parametrize("lang", LANGS)
def test_rows_carrying_a_flagged_entry_or_an_unapproved_claim_are_filtered(site, admin_user, lang):
    """What an admin could add by hand: FAQ rows sourced from or quoting a flagged entry,
    blocks quoting one (even signed by a person), a tier-3 claim approved by no one."""
    client = Client()
    before = content(client, lang)
    product = Product.main()
    for n in sorted(FLAGGED):
        e = site[n]
        FAQ.objects.create(
            question_ru=e.question_ru,
            answer_ru=e.answer_ru,
            question_uz=e.question_uz,
            answer_uz=e.answer_uz,
            source_kb=n,
            published_ru=True,
            published_uz=True,
        )
    q399 = site[399]
    FAQ.objects.create(  # a quote without a source number
        question_ru="Какие шансы?",
        answer_ru=f"Коротко:  {q399.answer_ru}\n",
        question_uz="Imkoniyat qanday?",
        answer_uz=f"Qisqasi: {q399.answer_uz.replace(chr(0x2018), chr(0x02BB))}",
        published_ru=True,
        published_uz=True,
    )
    FAQ.objects.create(
        question_ru=site[10].question_ru,
        answer_ru=site[10].answer_ru,
        question_uz=site[10].question_uz,
        answer_uz=site[10].answer_uz,
        source_kb=10,
        published_ru=True,
        published_uz=True,
    )

    def block(slug: str, sources: list[int], texts: list[int]) -> ProductBlock:
        return ProductBlock.objects.create(
            product=product,
            kind=BlockKind.SAFETY,
            slug=slug,
            order=99,
            title_ru=slug,
            title_uz=slug,
            text_ru="\n\n".join(site[n].answer_ru for n in texts),
            text_uz="\n\n".join(site[n].answer_uz for n in texts),
            source_kb=sources,
            approved=True,
            approved_at=timezone.now(),
        )

    block("flagged-signed", [233], [233]).approve(admin_user)  # rule 7 beats a signature
    block("flagged-quoted", [616], [616, 193])
    block("claim-unsigned", [10], [10])  # approved by no one, like the seed's --approve

    after = content(client, lang)
    assert leaks(after, forbidden(site, kept_off(site))) == []
    assert after["faq"] == before["faq"]
    assert after["product"]["blocks"] == before["product"]["blocks"]


@pytest.mark.parametrize("lang", LANGS)
def test_the_client_approval_is_what_publishes_a_tier3_claim(site, admin_user, lang):
    """Q10 (couples, tier 3): hidden while no one approved it; shown once a person
    approves the block, or once the client approves the entry in the KB."""
    client = Client()
    couples = ProductBlock.objects.get(slug="couples")
    faq = FAQ.objects.create(
        question_ru=site[10].question_ru,
        answer_ru=site[10].answer_ru,
        question_uz=site[10].question_uz,
        answer_uz=site[10].answer_uz,
        source_kb=10,
        published_ru=True,
        published_uz=True,
    )

    def shown() -> tuple[bool, bool]:
        body = content(client, lang)
        return (
            "couples" in {b["slug"] for b in body["product"]["blocks"]},
            faq.pk in {f["id"] for f in body["faq"]},
        )

    ProductBlock.objects.filter(pk=couples.pk).update(approved=True, approved_at=timezone.now())
    assert shown() == (False, False)
    couples.refresh_from_db()
    couples.approve(admin_user)
    assert shown() == (True, False)
    site[10].approve(admin_user)
    assert shown() == (True, True)


@pytest.mark.parametrize("lang", LANGS)
def test_an_edit_after_the_signature_takes_the_row_off_until_it_is_signed_again(
    site, admin_user, lang
):
    """A person's approval covers the text and sources they signed: a tier-3 source added
    later voids it, so the claim cannot ride on the old signature (review, batch 2)."""
    client = Client()
    block = ProductBlock.objects.approved().exclude(slug="couples").first()
    block.approve(admin_user)

    def shown() -> bool:
        return block.slug in {b["slug"] for b in content(client, lang)["product"]["blocks"]}

    assert shown()
    block.source_kb = [*block.source_kb, 10]
    block.save()
    block.refresh_from_db()
    assert (block.approved, block.approved_by_id, block.approved_at) == (False, None, None)
    assert not shown()
    block.approve(admin_user)
    assert shown()


def test_any_signed_text_edit_voids_a_section_approval_but_approving_with_the_edit_keeps_it(
    site, admin_user
):
    section = ProductSection.objects.filter(approved=True).first()
    section.approve(admin_user)
    section.text_ru = section.text_ru + " "
    section.save()
    section.refresh_from_db()
    assert not section.approved

    # the admin checkbox: the edit and the approval arrive in one save
    section.text_ru = section.text_ru.strip()
    section.approved = True
    section.save()
    section.refresh_from_db()
    assert section.approved

    # an unrelated field does not void it
    ProductBlock.objects.filter(slug="couples").update(approved=True)
    couples = ProductBlock.objects.get(slug="couples")
    couples.order += 1
    couples.save()
    couples.refresh_from_db()
    assert couples.approved


@pytest.mark.parametrize("lang", LANGS)
def test_an_entry_flagged_after_approval_takes_its_rows_off_the_site(site, lang):
    """Q224 is the second source of the 'what' section (the section stores only its first
    number) and of the folic-acid block; Q616 feeds the safety block and a FAQ entry."""
    client = Client()
    before = content(client, lang)
    assert {"what"} <= {s["key"] for s in before["product"]["sections"]}
    KBEntry.objects.filter(number__in=[224, 616]).update(needs_review=True)
    kb = refresh(site)
    after = content(client, lang)
    assert leaks(after, forbidden(kb, {224, 616})) == []
    assert "what" not in {s["key"] for s in after["product"]["sections"]}
    slugs = {b["slug"] for b in after["product"]["blocks"]}
    assert not {"folic-acid", "safety"} & slugs
    assert len(slugs) == len(before["product"]["blocks"]) - 2
    assert len(after["faq"]) == len(before["faq"]) - 1


def retyped(text: str) -> str:
    """What pasting into the admin does to a quote: other spaces, case and line breaks."""
    head, _sep, tail = text.partition(" ")
    return f"{head.upper()}\u00a0\n{tail.replace(' ', chr(0x00A0), 2)}"


@pytest.mark.parametrize("lang", LANGS)
def test_free_text_quoting_a_kept_off_entry_is_filtered(site, lang):
    """Articles, reviews and the settings texts carry no source number: a retyped quote of
    a flagged entry (Q381) or an unapproved claim (Q10) takes the article off the list and
    its page, the review off the list, and blanks the settings text. Nothing else moves."""
    client = Client()
    before = content(client, lang)
    flagged = getattr(site[381], f"answer_{lang}")
    claim = getattr(site[10], f"answer_{lang}")
    Article.objects.create(
        slug="claims-quote",
        category="questions",
        **{
            f"title_{lang}": "Savol / Вопрос",
            f"lead_{lang}": "Lead",
            f"body_{lang}": f"<p>Intro.</p><p><strong>{retyped(flagged)}</strong></p>",
            f"published_{lang}": True,
        },
    )
    review = Review.objects.create(
        name="A", **{f"text_{lang}": f"Rahmat! {retyped(claim)}"}, verified=True
    )
    settings_row = SiteSettings.load()
    setattr(settings_row, f"order_note_{lang}", retyped(flagged))
    settings_row.save()

    after = content(client, lang)
    assert leaks(after, forbidden(site, kept_off(site))) == []
    assert after["articles"] == before["articles"]
    assert client.get(f"{BASE}/content/articles/claims-quote", {"lang": lang}).status_code == 404
    assert review.pk not in {r["id"] for r in after["reviews"]}
    assert after["reviews"] == before["reviews"]
    assert after["settings"]["order_note"] == ""
    assert after["faq"] == before["faq"] and after["product"] == before["product"]


def test_the_quote_comparison_ignores_typography():
    """The admin's keyboard is not a way around rule 7: quotes, dashes, the Uzbek
    apostrophes, ё, soft hyphens and markup compare equal to the KB's own typing."""
    kb_typed = "Oʻzbek «Ёлка» — 100%\u00a0гарантии? Ha, bo‘ladi."
    admin_typed = '<p>O\'ZBEK "елка" - 100%   ГАРАН\u00adТИИ?</p> ha, bo`ladi.'
    assert public_content.comparable(kb_typed) == public_content.comparable(admin_typed)


# ------------------------------------------------------------------ test results


@pytest.mark.parametrize("lang", LANGS)
def test_every_test_outcome_carries_no_flagged_entry_and_no_unapproved_claim(site, lang):
    definition = testing.current_definition().definition
    paths = outcome_paths(definition)
    assert {verdict for verdict, _stop in paths} == VERDICTS
    texts = forbidden(site, kept_off(site))
    client = Client()
    assert leaks(client.get(f"{BASE}/test/definition", {"lang": lang}).json(), texts) == []
    for (verdict, stop), answers in paths.items():
        result = finish(client, answers, lang)
        assert leaks(result, texts) == [], (verdict, stop)
        assert result["paragraphs"], (verdict, stop)  # KB text is shown, not only titles
        if result["result_key"] == "product":
            assert result["no_guarantee"] == getattr(site[NO_GUARANTEE], f"answer_{lang}")
            assert result["cta"] == "product"
    # the definition's own texts (titles, the Uzbek fallback lines)
    specs = [spec.model_dump() for spec in definition.results.values()]
    assert leaks(specs, texts) == []


@pytest.mark.parametrize("lang", LANGS)
def test_result_skips_the_flagged_and_unapproved_entries_routing_points_at(site, lang):
    """The proposed recurrent-miscarriage hard stop (routing.yaml, enabled: false) points
    at Q193 (flagged) and Q232 / Q472 (tier 3): enabling it before the client approves
    them must not put them on the result page."""
    proposed = [s for s in testing.routing_table().hard_stops if not s.enabled]
    assert proposed and {193, 232, 472} <= {n for s in proposed for n in s.kb}
    kb_numbers = [79, *sorted(FLAGGED), *(n for s in proposed for n in s.kb)]
    texts = forbidden(site, kept_off(site))
    client = Client()
    for verdict in sorted(VERDICTS):
        submission = TestSubmission.objects.create(
            lang=lang, verdict=verdict, kb_numbers=kb_numbers, finished_at=timezone.now()
        )
        result = finish_session(client, submission.pk, lang)
        assert leaks(result, texts) == [], verdict
        paragraphs = result["paragraphs"]
        shown = {n for n in kb_numbers if getattr(site[n], f"answer_{lang}") in paragraphs}
        assert shown == {79, 148, 456}, verdict


@pytest.mark.parametrize("lang", LANGS)
def test_a_flagged_no_guarantee_line_is_never_shown(site, lang):
    """Rule 7 over rule 8: if Q9 itself were flagged, the product result would carry no
    Q9 text at all and offer a consultation instead of an order."""
    KBEntry.objects.filter(number=NO_GUARANTEE).update(needs_review=True)
    kb = refresh(site)
    client = Client()
    result = finish(client, BASE_ANSWERS, lang)
    assert result["result_key"] == "product"
    assert result["no_guarantee"] == "" and result["cta"] == "consult"
    assert leaks(result, forbidden(kb, {NO_GUARANTEE})) == []
    assert leaks(content(client, lang), forbidden(kb, {NO_GUARANTEE})) == []


# ------------------------------------------------------------------ figure strip


def test_figure_strip_numbers_come_from_publishable_entries():
    """The home page's figure strip is static copy (web/src/i18n): each figure must be in
    the answer of an entry the site may show, or be the test's own question count, and
    no flagged or unapproved tier-3 text may appear in it."""
    if not (ENTRIES_JSON.exists() and WEB_I18N.exists()):
        pytest.skip("kb/entries.json or web/src/i18n not present (CRM image)")
    rows = json.loads(ENTRIES_JSON.read_text(encoding="utf-8"))
    publishable = [
        r
        for r in rows
        if r["active"]
        and not r["needs_review"]
        and (r["risk_tier"] < RiskTier.CLINICAL or r["number"] == NO_GUARANTEE)
    ]
    blocked = [r for r in rows if r not in publishable]
    texts = [
        (r["number"], norm(r[f]))
        for r in blocked
        for f in ("question_ru", "answer_ru", "question_uz", "answer_uz")
        if r.get(f)
    ]
    for lang in LANGS:
        strip = json.loads((WEB_I18N / f"{lang}.json").read_text(encoding="utf-8"))["home"][
            "numbers"
        ]
        assert leaks(strip, texts) == [], lang
        answers = [r[f"answer_{lang}"] for r in publishable]
        for item in strip["items"]:
            figure = f"{item.get('prefix', '')}{item['value']}{item.get('suffix', '')}".strip()
            if item["value"] == testing.QUESTIONS_ASKED:
                continue  # "15 questions in the free test": the site's own number
            assert any(figure in a for a in answers), (lang, figure)
