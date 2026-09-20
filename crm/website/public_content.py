"""`/api/public/content/*` — read-only, unauthenticated, only published/approved/
verified content (TZ §7, §8, §16). Not rate-limited (the website server-renders from
these on every request)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from django.http import HttpRequest
from django.shortcuts import get_object_or_404
from ninja import Query, Router, Schema
from pydantic import Field

from core.pagination import PageParams, paginate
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


@router.get("/settings", response=SettingsOut, summary="Contacts, delivery terms, currency")
def api_settings(request: HttpRequest, params: Query[LangQuery]):
    s = SiteSettings.load()
    lang = params.lang
    return {
        "brand_name": s.text("brand_name", lang),
        "phone": s.phone,
        "telegram": s.telegram,
        "delivery_text": s.text("delivery_text", lang),
        "order_note": s.text("order_note", lang),
        "currency": s.currency,
    }


@router.get("/product", response=ProductOut, summary="Product: approved sections, variants, media")
def api_product(request: HttpRequest, params: Query[LangQuery]):
    lang = params.lang
    product = Product.main()
    sections = [
        {"key": s.key, "text": getattr(s, f"text_{lang}") or s.text_ru}
        for s in product.sections.filter(approved=True)
        if getattr(s, f"text_{lang}") or s.text_ru
    ]
    variants = [
        {
            "id": v.pk,
            "sku": v.sku,
            "title": v.title(lang),
            "capsules": v.capsules,
            "price": int(v.price) if v.price is not None else None,
            "old_price": int(v.old_price) if v.old_price is not None else None,
        }
        for v in product.variants.filter(active=True)
    ]
    media = [
        {"kind": m.kind, "url": m.file.url, "title": m.title(lang)}
        for m in product.media.filter(published=True)
        if m.file
    ]
    blocks = [
        {
            "kind": b.kind,
            "slug": b.slug,
            "title": b.title(lang),
            "text": b.text(lang),
            "source_kb": [n for n in b.source_kb if isinstance(n, int)],
        }
        for b in product.blocks.approved()
        if b.text(lang)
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
    return [
        {
            "id": f.pk,
            "question": getattr(f, f"question_{lang}"),
            "answer": getattr(f, f"answer_{lang}"),
        }
        for f in rows
    ]


@router.get("/reviews", response=list[ReviewOut], summary="Verified reviews only")
def api_reviews(request: HttpRequest, params: Query[LangQuery]):
    lang = params.lang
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
        if r.text(lang)
    ]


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
    rows = Article.objects.filter(**{f"published_{lang}": True}).exclude(**{f"title_{lang}": ""})
    if filters.category and filters.category in ArticleCategory.values:
        rows = rows.filter(category=filters.category)
    result = paginate(rows, page)
    result["items"] = [_article_summary(a, lang) for a in result["items"]]
    return result


@router.get("/articles/{slug}", response=ArticleOut, summary="One published article")
def api_article(request: HttpRequest, slug: str, params: Query[LangQuery]):
    lang = params.lang
    article = get_object_or_404(
        Article.objects.filter(**{f"published_{lang}": True}).exclude(**{f"title_{lang}": ""}),
        slug=slug,
    )
    return {
        **_article_summary(article, lang),
        "body_html": getattr(article, f"body_{lang}"),
        "author": article.author,
        "meta_description": getattr(article, f"meta_description_{lang}"),
    }


def variant_or_404(variant_id: int) -> ProductVariant:
    return get_object_or_404(ProductVariant.objects.filter(active=True), pk=variant_id)
