"""Seed one clearly labelled example per admin content section (phone check 2026-09-24,
plans/megafertil-phone-fixes.md S5), so the owner can see that what the admin holds
reaches the site: an article, a verified review, a FAQ entry and a product photo, each in
uz and ru and marked «Namuna» / «Пример».

The copy is meta text about the check itself: no product claims, numbers or medical
wording (CLAUDE.md rule 7). Prices, the company phone and the Telegram link are client
data and are never filled here; the command lists what is still empty. The photo is a
byte copy of the client's own `web/public/img/product/megafertil-180-front-768.webp`,
shipped next to this file because the CRM image does not contain `web/`.

Idempotent: each example is found by its own marker (article slug, review source note,
FAQ question, photo title + file name) and updated in place. `--remove` deletes exactly
those rows and the uploaded photo, nothing else. The examples are for a local check:
remove them before the site goes public (the trust strip counts the sample review).
"""

from __future__ import annotations

from itertools import chain
from pathlib import Path

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import models, transaction
from django.urls import reverse
from django.utils import timezone

from kb.models import KBEntry, UzStatus
from website.management.commands.seed_website_demo import (
    BLOCK_SOURCES,
    FAQ_SOURCES,
    SECTION_SOURCES,
)
from website.models import (
    FAQ,
    Article,
    ArticleCategory,
    MediaKind,
    Product,
    ProductBlock,
    ProductMedia,
    ProductSection,
    ProductVariant,
    Review,
    SiteSettings,
)

DEMO_PHOTO = Path(__file__).resolve().parent / "demo_assets" / "megafertil-180-front-768.webp"
MEDIA_NAME = "namuna-rasm.webp"  # stored as product/namuna-rasm.webp (upload_to="product/")
MEDIA_PREFIX = "product/namuna-rasm"  # the storage may add a suffix if the name is taken

ARTICLE_SLUG = "namuna-maqola"
ARTICLE_FIELDS = {
    "category": ArticleCategory.QUESTIONS,
    "title_uz": "Namuna maqola: admin tekshiruvi",
    "title_ru": "Пример статьи: проверка админки",
    "lead_uz": (
        "Bu maqola namuna sifatida qoʻshilgan. U admin panelda yozilgan matn saytda qanday "
        "koʻrinishini tekshirish uchun kerak."
    ),
    "lead_ru": (
        "Эта статья добавлена как пример. Она нужна, чтобы проверить, как текст из админки "
        "выглядит на сайте."
    ),
    "body_uz": (
        "<p>Maqolalar admin panelda yoziladi: Админпанель → Статьи. Har bir maqola oʻzbek va "
        "rus tillarida alohida eʼlon qilinadi.</p>"
        "<p>Bu namuna mahsulot haqida hech qanday maʼlumot bermaydi. Tekshiruvdan keyin uni "
        "oʻchiring yoki oʻz maqolangiz bilan almashtiring.</p>"
    ),
    "body_ru": (
        "<p>Статьи пишутся в админке: Админпанель → Статьи. Каждая статья публикуется "
        "отдельно на узбекском и на русском.</p>"
        "<p>Этот пример ничего не сообщает о продукте. После проверки удалите его или "
        "замените своей статьёй.</p>"
    ),
    "meta_description_uz": "Namuna maqola: admin paneldagi matn saytda tekshiriladi.",
    "meta_description_ru": "Пример статьи: проверка текста из админки на сайте.",
    "author": "",
    "published_uz": True,
    "published_ru": True,
}

REVIEW_MARK = "demo content (seed_demo_content)"
REVIEW_FIELDS = {
    "name": "Namuna (demo)",
    "city": "",
    "text_uz": (
        "Bu namuna, haqiqiy xaridorning fikri emas. U admin panelda tasdiqlangan sharh saytda "
        "qanday koʻrinishini tekshirish uchun qoʻshilgan."
    ),
    "text_ru": (
        "Это пример, а не мнение реального покупателя. Он добавлен, чтобы проверить, как "
        "отзыв, отмеченный в админке как проверенный, выглядит на сайте."
    ),
    "verified": True,
}

FAQ_FIELDS = {
    "question_uz": "Namuna: saytdagi savollar qayerdan olinadi?",
    "answer_uz": (
        "Saytdagi savol va javoblar admin panelda tahrirlanadi: Админпанель → Вопросы и "
        "ответы. Bu namuna tekshiruv uchun qoʻshilgan."
    ),
    "question_ru": "Пример: откуда берутся вопросы на сайте?",
    "answer_ru": (
        "Вопросы и ответы сайта редактируются в админке: Админпанель → Вопросы и ответы. "
        "Этот пример добавлен для проверки."
    ),
    "published_uz": True,
    "published_ru": True,
}

MEDIA_FIELDS = {
    "kind": MediaKind.IMAGE,
    "title_uz": "Namuna rasm",
    "title_ru": "Пример фото",
    "published": True,
}

# How many FAQ entries the site shows outside /faq (web/pages/index/+data.ts slices 4,
# web/pages/megafertil/+Page.tsx slices 6).
HOME_FAQ_LIMIT = 4
PRODUCT_FAQ_LIMIT = 6


def demo_rows() -> dict[str, models.QuerySet]:
    """The seeded examples, each found by its own marker (and nothing else)."""
    return {
        "article": Article.objects.filter(slug=ARTICLE_SLUG),
        "review": Review.objects.filter(source_note=REVIEW_MARK),
        "faq": FAQ.objects.filter(source_kb__isnull=True, question_ru=FAQ_FIELDS["question_ru"]),
        "media": ProductMedia.objects.filter(
            title_ru=MEDIA_FIELDS["title_ru"], file__startswith=MEDIA_PREFIX
        ),
    }


def site_path(path: str, lang: str) -> str:
    """The site's URL scheme (web/src/lib/locale.ts): uz at "/…", ru at "/ru/…"."""
    if lang == "uz":
        return path
    return "/ru" if path == "/" else f"/ru{path}"


def uzbek_sources() -> dict[str, set[int]]:
    """KB numbers behind the product sections, blocks and FAQ: the seed_website_demo
    sources plus whatever the rows point at (an admin may have added some)."""
    blocks = chain.from_iterable(ProductBlock.objects.values_list("source_kb", flat=True))
    sections = ProductSection.objects.exclude(source_kb=None).values_list("source_kb", flat=True)
    faq = FAQ.objects.exclude(source_kb=None).values_list("source_kb", flat=True)
    return {
        "product sections": set(chain.from_iterable(SECTION_SOURCES.values())) | set(sections),
        "product blocks": set(chain.from_iterable(s["sources"] for s in BLOCK_SOURCES))
        | {n for n in blocks if isinstance(n, int) and not isinstance(n, bool)},
        "FAQ": set(FAQ_SOURCES) | set(faq),
    }


def _next_order(queryset: models.QuerySet, exclude: models.QuerySet) -> int:
    """One past the highest order among the other rows, so the example is listed last."""
    last = queryset.exclude(pk__in=exclude.values("pk")).aggregate(m=models.Max("order"))["m"]
    return 0 if last is None else min(last + 1, 32767)


def _one(queryset: models.QuerySet, new: models.Model) -> models.Model:
    """The first marked row, or a new one; stray duplicates are removed (exactly one)."""
    rows = list(queryset.order_by("pk"))
    for extra in rows[1:]:
        _delete(extra)
    return rows[0] if rows else new


def _delete(row: models.Model) -> None:
    if isinstance(row, ProductMedia) and row.file:
        row.file.delete(save=False)  # the row never takes its upload with it
    row.delete()


class Command(BaseCommand):
    help = "Seed one labelled example (article, review, FAQ, photo) to check the admin."

    def add_arguments(self, parser):
        parser.add_argument(
            "--remove", action="store_true", help="delete exactly the seeded examples"
        )
        parser.add_argument("--site-url", default="http://localhost:8081", help="website base")
        parser.add_argument("--admin-url", default="http://localhost:8010", help="admin base")
        parser.add_argument("--crm-ui-url", default="http://localhost:8080", help="CRM UI base")

    def handle(self, *args, **options):
        self.site = options["site_url"].rstrip("/")
        self.admin = options["admin_url"].rstrip("/")
        self.crm_ui = options["crm_ui_url"].rstrip("/")
        if options["remove"]:
            self._remove()
            return
        rows = self._seed()
        self._report(rows)
        self._client_data()
        self._uzbek_hint()
        self.stdout.write(
            "\nThese are samples for a local check. Remove them before the site goes public:"
            "\n  python manage.py seed_demo_content --remove"
        )

    # -- seeding ---------------------------------------------------------------------

    @transaction.atomic
    def _seed(self) -> dict[str, models.Model]:
        marked = demo_rows()
        article = _one(marked["article"], Article(slug=ARTICLE_SLUG))
        self._assign(article, ARTICLE_FIELDS, published_at=timezone.now())
        article.save()  # bodies are sanitised on save (website/html.py)

        review = _one(marked["review"], Review(source_note=REVIEW_MARK))
        # seeded, not verified by a person: verified_by stays empty, the note says why
        self._assign(review, REVIEW_FIELDS, verified_at=review.verified_at or timezone.now())
        review.save()

        faq = _one(marked["faq"], FAQ())
        self._assign(faq, FAQ_FIELDS, order=_next_order(FAQ.objects.all(), marked["faq"]))
        faq.save()

        return {"article": article, "review": review, "faq": faq, "media": self._seed_media()}

    def _seed_media(self) -> ProductMedia:
        marked = demo_rows()["media"]
        product = Product.main()
        media = _one(marked, ProductMedia(product=product))
        others = ProductMedia.objects.filter(kind=MediaKind.IMAGE)
        self._assign(media, MEDIA_FIELDS, product=product, order=_next_order(others, marked))
        if not media.file or not media.file.storage.exists(media.file.name):
            content = ContentFile(DEMO_PHOTO.read_bytes(), name=MEDIA_NAME)
            # set explicitly: the slim image's mimetypes table has no .webp
            content.content_type = "image/webp"
            media.file.save(MEDIA_NAME, content, save=False)
        media.save()
        return media

    @staticmethod
    def _assign(row: models.Model, fields: dict, **extra) -> None:
        for name, value in {**fields, **extra}.items():
            setattr(row, name, value)

    @transaction.atomic
    def _remove(self) -> None:
        removed = []
        for key, queryset in demo_rows().items():
            rows = list(queryset)
            for row in rows:
                _delete(row)
            if rows:
                removed.append(f"{key}: {len(rows)}")
        if removed:
            self.stdout.write("removed the demo examples: " + ", ".join(removed))
        else:
            self.stdout.write("nothing to remove: no demo examples found")

    # -- report ----------------------------------------------------------------------

    def _url(self, path: str, lang: str) -> str:
        return f"{self.site}{site_path(path, lang)}"

    def _admin_link(self, row: models.Model) -> str:
        opts = row._meta
        path = reverse(f"admin:{opts.app_label}_{opts.model_name}_change", args=[row.pk])
        return f"{self.admin}{path}"

    def _report(self, rows: dict[str, models.Model]) -> None:
        write = self.stdout.write
        write("Demo content seeded: one example per section, marked «Namuna» / «Пример».\n")

        article = rows["article"]
        write(f"Article «{article.title_ru}» — admin: {self._admin_link(article)}")
        for lang in ("uz", "ru"):
            detail = self._url(f"/articles/{ARTICLE_SLUG}", lang)
            write(f"  {lang}: {detail}  (list: {self._url('/articles', lang)})")

        review = rows["review"]
        write(f"Review «{review.name}», verified — admin: {self._admin_link(review)}")
        for lang in ("uz", "ru"):
            write(
                f"  {lang}: {self._url('/megafertil#reviews', lang)}  (and the review count in "
                f"the trust strip on {self._url('/', lang)})"
            )

        faq = rows["faq"]
        write(f"FAQ «{faq.question_ru}» — admin: {self._admin_link(faq)}")
        for lang in ("uz", "ru"):
            write(f"  {lang}: {self._faq_places(faq, lang)}")

        media = rows["media"]
        # product media has no admin page of its own: it is an inline on the product page
        product_page = self._admin_link(media.product)
        write(f"Photo «{media.title_ru}» — admin: {product_page} (медиа продукта)")
        write(f"  file: {self.site}{media.file.url}")
        for lang in ("uz", "ru"):
            write(f"  {lang}: {self._url('/megafertil#photos', lang)}  (after the client photos)")

    def _faq_places(self, faq: FAQ, lang: str) -> str:
        # the same filter as the public API (website/public_content.py, api_faq)
        published = FAQ.objects.filter(**{f"published_{lang}": True}).exclude(
            **{f"question_{lang}": ""}
        )
        order = list(published.values_list("pk", flat=True))
        position = order.index(faq.pk) + 1
        places = [f"{self._url('/faq', lang)} (position {position} of {len(order)})"]
        if position <= PRODUCT_FAQ_LIMIT:
            places.append(self._url("/megafertil#faq", lang))
        if position <= HOME_FAQ_LIMIT:
            places.append(self._url("/", lang))
        return ", ".join(places)

    def _client_data(self) -> None:
        """Client data is typed in by the owner, never invented here (CLAUDE.md §13.7)."""
        site = SiteSettings.objects.filter(pk=1).first()
        empty = [
            label
            for label, value in (
                ("contact phone", site.phone if site else ""),
                ("Telegram link", site.telegram if site else ""),
            )
            if not value
        ]
        unpriced = list(
            ProductVariant.objects.filter(active=True, price__isnull=True).values_list(
                "sku", flat=True
            )
        )
        if not empty and not unpriced:
            return
        self.stdout.write("\nLeft for you to type in the admin (this command never invents them):")
        if empty:
            self.stdout.write(
                f"  Настройки сайта: {', '.join(empty)} empty — "
                f"{self.admin}{reverse('admin:website_sitesettings_changelist')}"
            )
        if unpriced:
            self.stdout.write(
                f"  Варианты продукта: no price on {', '.join(unpriced)} — "
                f"{self.admin}{reverse('admin:website_productvariant_changelist')}"
            )

    def _uzbek_hint(self) -> None:
        """KB entries behind the Uzbek product texts and FAQ that still wait for approval."""
        groups = uzbek_sources()
        wanted = set().union(*groups.values())
        entries = {e.number: e for e in KBEntry.objects.filter(number__in=wanted)}
        pending = {
            n for n, e in entries.items() if e.uz_status != UzStatus.APPROVED or not e.answer_uz
        }
        missing = sorted(wanted - set(entries))
        write = self.stdout.write
        write("\nUzbek site:")
        if not pending and not missing:
            write("  every KB entry behind the product texts and FAQ is approved in Uzbek.")
            return
        write(
            "  approve these KB entries in Uzbek in the CRM UI "
            f"({self.crm_ui}/kb/<number>), then run\n"
            "  `python manage.py seed_website_demo --approve` (without --approve it\n"
            "  unpublishes the FAQ). A section or block gets Uzbek text only when all of its\n"
            "  entries are approved; a text that changes loses its approval, approve it again\n"
            "  in the admin."
        )
        for label, numbers in groups.items():
            waiting = sorted(numbers & pending)
            if waiting:
                write(f"  {label} ({len(waiting)}): " + ", ".join(f"Q{n}" for n in waiting))
        if missing:
            write("  not in the KB (run ingest_kb): " + ", ".join(f"Q{n}" for n in missing))
        write(f"  {len(pending)} distinct entries in total")
