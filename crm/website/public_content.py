"""`/api/public/content/*` — read-only, unauthenticated, only published/approved/
verified content (TZ §7, §8, §16). Not rate-limited (the website server-renders from
these on every request).

Rule 7 is enforced here, not trusted to the admin: no row reaches the site while it
names or quotes a KB entry flagged needs_review (or inactive), or a clinical claim
(risk tier 3) the client has not approved — see `ClaimGuard`. The test result applies
the same `publishable` rule (website/testing.py)."""

from __future__ import annotations

import html
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from django.db.models import Q, QuerySet
from django.http import Http404, HttpRequest
from django.shortcuts import get_object_or_404
from django.utils.html import strip_tags
from ninja import Query, Router, Schema
from pydantic import Field

from core.pagination import PageParams, paginate
from kb.models import KBEntry, RiskTier
from website.models import (
    FAQ,
    Article,
    ArticleCategory,
    Product,
    ProductVariant,
    Review,
    SiteSettings,
)

router = Router(tags=["public-content"])

Lang = Literal["uz", "ru"]

NO_GUARANTEE_KB = 9  # rule 8: the no-guarantee line on every product close
QUOTED_FIELDS = ("question_ru", "answer_ru", "question_uz", "answer_uz")


def unapproved_claim(entry: KBEntry, *, no_guarantee_kb: int = NO_GUARANTEE_KB) -> bool:
    """A clinical claim (risk tier 3) without the client's KB sign-off. Q9 is the
    exception: rule 8 puts it on every product close, and it is tier 3 only because it
    names the 100% guarantee it declines."""
    return (
        entry.risk_tier == RiskTier.CLINICAL
        and not entry.approved
        and entry.number != no_guarantee_kb
    )


def publishable(entry: KBEntry, lang: str, *, no_guarantee_kb: int = NO_GUARANTEE_KB) -> bool:
    """Rule 7 on the public site: speakable in the language (active, not flagged, an
    approved Uzbek text for uz) and not an unapproved clinical claim."""
    return entry.speakable_in(lang) and not unapproved_claim(entry, no_guarantee_kb=no_guarantee_kb)


# Typography an admin's keyboard changes without changing the words: each variant maps
# to one spelling (or to nothing) before quotes are compared.
_TYPOGRAPHY = str.maketrans(
    {
        **dict.fromkeys("‘’ʻʼ`´", "'"),
        **dict.fromkeys("«»„“”", '"'),
        **dict.fromkeys("‐‑‒–—―−", "-"),
        "ё": "е",
        "Ё": "е",
        **dict.fromkeys("\u00ad\u200b\u200c\u200d\u2060\ufeff", None),
    }
)


def comparable(text: str) -> str:
    """A text as quotes are compared: markup stripped and entities decoded, one spelling
    per quote mark, dash and apostrophe, case and whitespace folded."""
    if "<" in text or "&" in text:
        text = html.unescape(strip_tags(text))
    return " ".join(text.translate(_TYPOGRAPHY).casefold().split())


def _quotes(entries: Iterable[KBEntry]) -> tuple[str, ...]:
    found = (comparable(getattr(e, f)) for e in entries for f in QUOTED_FIELDS)
    return tuple(dict.fromkeys(q for q in found if q))


@dataclass(frozen=True)
class ClaimGuard:
    """What rule 7 keeps off the public site, loaded once per request: entries flagged
    needs_review or inactive (`never`) and unapproved clinical claims (`claims`). A row
    is withheld when it names one as a source or quotes its question or answer verbatim
    in either language (typography aside; a partial quote is not detected, so the source
    number stays the primary gate). A row a person approved in the admin (a product
    section or block with `approved_by`) may carry the claims it was approved with, never
    a flagged entry; the seed's bulk `--approve` is no one's approval."""

    never: frozenset[int]
    claims: frozenset[int]
    never_quotes: tuple[str, ...]
    claim_quotes: tuple[str, ...]

    @classmethod
    def load(cls) -> ClaimGuard:
        rows = list(
            KBEntry.objects.filter(
                Q(active=False)
                | Q(needs_review=True)
                | Q(risk_tier=RiskTier.CLINICAL, approved_at__isnull=True)
            ).only("number", "active", "needs_review", "risk_tier", "approved_at", *QUOTED_FIELDS)
        )
        never = [e for e in rows if not e.speakable]
        claims = [e for e in rows if e.speakable and unapproved_claim(e)]
        return cls(
            never=frozenset(e.number for e in never),
            claims=frozenset(e.number for e in claims),
            never_quotes=_quotes(never),
            claim_quotes=_quotes(claims),
        )

    def allows(self, sources: Iterable[object], *texts: str, signed: bool = False) -> bool:
        blocked = self.never if signed else self.never | self.claims
        if any(isinstance(n, int) and n in blocked for n in sources):
            return False
        quotes = self.never_quotes if signed else self.never_quotes + self.claim_quotes
        shown = [comparable(t) for t in texts if t]
        return not any(q in s for s in shown for q in quotes)

    def clean(self, text: str) -> str:
        """A single text (settings, captions): blank when it quotes a kept-off entry."""
        return text if self.allows((), text) else ""


class LangQuery(Schema):
    lang: Lang = "uz"


class SettingsOut(Schema):
    brand_name: str
    phone: str
    telegram: str
    delivery_text: str
    order_note: str
    currency: str


class VariantOut(Schema):
    id: int
    sku: str
    title: str
    capsules: int
    price: int | None
    old_price: int | None


class MediaOut(Schema):
    kind: str
    url: str
    title: str


class SectionOut(Schema):
    key: str
    text: str


class BlockOut(Schema):
    kind: str
    slug: str
    title: str
    text: str
    source_kb: list[int]


class ProductOut(Schema):
    name: str
    sections: list[SectionOut]
    blocks: list[BlockOut]
    variants: list[VariantOut]
    media: list[MediaOut]


class FaqOut(Schema):
    id: int
    question: str
    answer: str


class ReviewOut(Schema):
    id: int
    name: str
    city: str
    text: str
    rating: int
    date: datetime


class ArticleSummary(Schema):
    slug: str
    title: str
    lead: str
    category: str
    cover: str
    published_at: datetime


class ArticleOut(ArticleSummary):
    body_html: str
    author: str
    meta_description: str


class ArticlePage(Schema):
    items: list[ArticleSummary]
    total: int
    page: int
    page_size: int


class ArticleFilters(Schema):
    lang: Lang = "uz"
    category: str | None = Field(default=None, max_length=20)


def own(obj: object, field: str, lang: str) -> str:
    """The text in the requested language only: an Uzbek page never falls back to the
    Russian text (owner decision 2026-10-02, plan decision D2 (a)); the row is left out."""
    return getattr(obj, f"{field}_{lang}", "") or ""


@router.get("/settings", response=SettingsOut, summary="Contacts, delivery terms, currency")
def api_settings(request: HttpRequest, params: Query[LangQuery]):
    s = SiteSettings.load()
    lang = params.lang
    guard = ClaimGuard.load()
    return {
        "brand_name": guard.clean(own(s, "brand_name", lang)),
        "phone": s.phone,
        "telegram": s.telegram,
        "delivery_text": guard.clean(own(s, "delivery_text", lang)),
        "order_note": guard.clean(own(s, "order_note", lang)),
        "currency": s.currency,
    }


@router.get("/product", response=ProductOut, summary="Product: approved sections, variants, media")
def api_product(request: HttpRequest, params: Query[LangQuery]):
    lang = params.lang
    product = Product.main()
    guard = ClaimGuard.load()
    shown_sections = ((s, own(s, "text", lang)) for s in product.sections.filter(approved=True))
    sections = [
        {"key": s.key, "text": text}
        for s, text in shown_sections
        if text and guard.allows([s.source_kb], text, signed=s.approved_by_id is not None)
    ]
    variants = [
        {
            "id": v.pk,
            "sku": v.sku,
            "title": own(v, "title", lang),
            "capsules": v.capsules,
            "price": int(v.price) if v.price is not None else None,
            "old_price": int(v.old_price) if v.old_price is not None else None,
        }
        for v in product.variants.filter(active=True)
    ]
    media = [
        {"kind": m.kind, "url": m.file.url, "title": guard.clean(own(m, "title", lang))}
        for m in product.media.filter(published=True)
        if m.file
    ]
    blocks = [
        {
            "kind": b.kind,
            "slug": b.slug,
            "title": own(b, "title", lang),
            "text": own(b, "text", lang),
            "source_kb": [n for n in b.source_kb if isinstance(n, int)],
        }
        for b in product.blocks.approved()
        if own(b, "title", lang)
        and own(b, "text", lang)
        and guard.allows(
            b.source_kb,
            own(b, "title", lang),
            own(b, "text", lang),
            signed=b.approved_by_id is not None,
        )
    ]
    return {
        "name": product.name,
        "sections": sections,
        "blocks": blocks,
        "variants": variants,
        "media": media,
    }


@router.get("/faq", response=list[FaqOut], summary="Published FAQ entries")
def api_faq(request: HttpRequest, params: Query[LangQuery]):
    lang = params.lang
    rows = FAQ.objects.filter(**{f"published_{lang}": True}).exclude(**{f"question_{lang}": ""})
    guard = ClaimGuard.load()
    return [
        {
            "id": f.pk,
            "question": getattr(f, f"question_{lang}"),
            "answer": getattr(f, f"answer_{lang}"),
        }
        for f in rows
        if guard.allows([f.source_kb], getattr(f, f"question_{lang}"), getattr(f, f"answer_{lang}"))
    ]


@router.get("/reviews", response=list[ReviewOut], summary="Verified reviews only")
def api_reviews(request: HttpRequest, params: Query[LangQuery]):
    lang = params.lang
    guard = ClaimGuard.load()
    return [
        {
            "id": r.pk,
            "name": r.name,
            "city": r.city,
            "text": r.text(lang),
            "rating": r.rating,
            "date": r.verified_at or r.created_at,
        }
        for r in Review.objects.filter(verified=True)
        if r.text(lang) and guard.allows((), r.text(lang))
    ]


def _published_articles(lang: str) -> QuerySet[Article]:
    return Article.objects.filter(**{f"published_{lang}": True}).exclude(**{f"title_{lang}": ""})


ARTICLE_TEXTS = ("title", "lead", "body", "meta_description")


def _article_allowed(a: Article, lang: str, guard: ClaimGuard) -> bool:
    return guard.allows((), *(getattr(a, f"{f}_{lang}") for f in ARTICLE_TEXTS))


def _article_summary(a: Article, lang: str) -> dict:
    return {
        "slug": a.slug,
        "title": getattr(a, f"title_{lang}"),
        "lead": getattr(a, f"lead_{lang}"),
        "category": a.category,
        "cover": a.cover.url if a.cover else "",
        "published_at": a.published_at,
    }


@router.get("/articles", response=ArticlePage, summary="Published articles")
def api_articles(request: HttpRequest, filters: Query[ArticleFilters], page: Query[PageParams]):
    lang = filters.lang
    rows = _published_articles(lang)
    if filters.category and filters.category in ArticleCategory.values:
        rows = rows.filter(category=filters.category)
    # withheld before paginating, so the total and the pages count only what is shown
    guard = ClaimGuard.load()
    texts = rows.only("pk", *(f"{f}_{lang}" for f in ARTICLE_TEXTS))
    withheld = [a.pk for a in texts if not _article_allowed(a, lang, guard)]
    result = paginate(rows.exclude(pk__in=withheld), page)
    result["items"] = [_article_summary(a, lang) for a in result["items"]]
    return result


@router.get("/articles/{slug}", response=ArticleOut, summary="One published article")
def api_article(request: HttpRequest, slug: str, params: Query[LangQuery]):
    lang = params.lang
    article = get_object_or_404(_published_articles(lang), slug=slug)
    if not _article_allowed(article, lang, ClaimGuard.load()):
        raise Http404
    return {
        **_article_summary(article, lang),
        "body_html": getattr(article, f"body_{lang}"),
        "author": article.author,
        "meta_description": getattr(article, f"meta_description_{lang}"),
    }


def variant_or_404(variant_id: int) -> ProductVariant:
    return get_object_or_404(ProductVariant.objects.filter(active=True), pk=variant_id)
