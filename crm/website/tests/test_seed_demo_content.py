"""`seed_demo_content`: one labelled example per admin content section, visible through
the public API in uz and ru, idempotent, and `--remove` deletes only those rows."""

from __future__ import annotations

import re
from io import StringIO
from pathlib import Path
from types import SimpleNamespace

import pytest
from django.conf import settings as django_settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management import call_command
from django.test import Client
from minio.error import S3Error

from kb.models import KBEntry, UzStatus
from website.management.commands.seed_demo_content import (
    ARTICLE_SLUG,
    DEMO_PHOTO,
    FAQ_FIELDS,
    MEDIA_FIELDS,
    REVIEW_MARK,
    demo_rows,
)
from website.models import (
    FAQ,
    Article,
    ArticleCategory,
    MediaKind,
    Product,
    ProductMedia,
    ProductVariant,
    Review,
    SiteSettings,
)

pytestmark = pytest.mark.django_db

BASE = "/api/public/content"


@pytest.fixture(autouse=True)
def media_root(settings, tmp_path) -> Path:
    """Uploads go to a temp folder through the filesystem storage; MinIO is never touched."""
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
    return settings.MEDIA_ROOT


@pytest.fixture
def existing_content(db) -> dict:
    """Content an admin already has: none of it may be touched by the command."""
    faq = FAQ.objects.create(
        question_ru="Как хранить?", answer_ru="Ответ.", source_kb=9, order=3, published_ru=True
    )
    review = Review.objects.create(name="Malika", text_ru="Спасибо", verified=True)
    article = Article.objects.create(
        slug="real", category=ArticleCategory.SLEEP, title_ru="Сон", published_ru=True
    )
    media = ProductMedia(product=Product.main(), kind=MediaKind.IMAGE, title_ru="Коробка")
    media.file.save("box.webp", ContentFile(b"real photo"), save=False)
    media.published = True
    media.save()
    return {"faq": faq, "review": review, "article": article, "media": media}


def run(*args: str) -> str:
    out = StringIO()
    call_command("seed_demo_content", *args, stdout=out, stderr=out)
    return out.getvalue()


def counts() -> dict[str, int]:
    return {
        "article": Article.objects.count(),
        "review": Review.objects.count(),
        "faq": FAQ.objects.count(),
        "media": ProductMedia.objects.count(),
    }


def test_creates_one_labelled_example_per_section(existing_content):
    run()
    rows = {key: list(qs) for key, qs in demo_rows().items()}
    assert {key: len(found) for key, found in rows.items()} == {
        "article": 1,
        "review": 1,
        "faq": 1,
        "media": 1,
    }

    article = rows["article"][0]
    assert article.slug == ARTICLE_SLUG == "namuna-maqola"
    assert article.title_uz == "Namuna maqola: admin tekshiruvi"
    assert article.title_ru == "Пример статьи: проверка админки"
    assert article.published_uz and article.published_ru
    assert article.category in ArticleCategory.values
    assert article.lead_uz and article.lead_ru
    assert article.body_uz.startswith("<p>") and article.body_ru.startswith("<p>")

    review = rows["review"][0]
    assert review.name == "Namuna (demo)" and review.source_note == REVIEW_MARK
    assert review.verified and review.verified_at is not None
    assert "namuna" in review.text_uz.lower() and "пример" in review.text_ru.lower()
    assert "реального покупателя" in review.text_ru  # says plainly it is not a customer

    faq = rows["faq"][0]
    assert faq.question_uz.startswith("Namuna:") and faq.question_ru.startswith("Пример:")
    assert "Вопросы и ответы" in faq.answer_ru and "savol-javoblar" in faq.answer_uz
    # the Uzbek samples carry no Russian words (owner, 2026-10-02)
    assert not re.search("[А-Яа-яЁё]", faq.answer_uz + article.body_uz)
    assert faq.published_uz and faq.published_ru and faq.source_kb is None
    assert faq.order > existing_content["faq"].order  # listed last

    media = rows["media"][0]
    assert media.kind == MediaKind.IMAGE and media.published
    assert (media.title_uz, media.title_ru) == ("Namuna rasm", "Пример фото")
    assert media.title_ru == MEDIA_FIELDS["title_ru"]
    assert media.file.name.startswith("product/namuna-rasm")
    with default_storage.open(media.file.name, "rb") as stored:
        assert stored.read() == DEMO_PHOTO.read_bytes()


def test_rerun_updates_the_same_rows(existing_content, media_root):
    run()
    first = {key: [row.pk for row in qs] for key, qs in demo_rows().items()}
    before = counts()
    photo = demo_rows()["media"].get().file.name
    # an admin edit to an example is put back by the next run, on the same row
    FAQ.objects.filter(pk=first["faq"][0]).update(published_uz=False, answer_uz="x")

    run()
    assert counts() == before
    assert {key: [row.pk for row in qs] for key, qs in demo_rows().items()} == first
    faq = demo_rows()["faq"].get()
    assert faq.published_uz and faq.answer_uz == FAQ_FIELDS["answer_uz"]
    assert demo_rows()["media"].get().file.name == photo  # not uploaded twice
    assert sorted(p.name for p in (media_root / "product").iterdir()) == [
        "box.webp",
        Path(photo).name,
    ]


def test_a_lost_photo_is_uploaded_again(db):
    run()
    media = demo_rows()["media"].get()
    default_storage.delete(media.file.name)
    run()
    media.refresh_from_db()
    assert default_storage.exists(media.file.name)
    assert ProductMedia.objects.count() == 1


@pytest.mark.parametrize("lang", ["uz", "ru"])
def test_every_example_reaches_the_public_api(existing_content, lang):
    run()
    client = Client()
    article = Article.objects.get(slug=ARTICLE_SLUG)
    title = getattr(article, f"title_{lang}")

    listing = client.get(f"{BASE}/articles?lang={lang}").json()
    assert title in [a["title"] for a in listing["items"]]
    detail = client.get(f"{BASE}/articles/{ARTICLE_SLUG}?lang={lang}")
    assert detail.status_code == 200 and detail.json()["body_html"].startswith("<p>")

    faq = client.get(f"{BASE}/faq?lang={lang}").json()
    assert faq[-1]["question"] == FAQ_FIELDS[f"question_{lang}"]  # ordered last

    reviews = client.get(f"{BASE}/reviews?lang={lang}").json()
    sample = next(r for r in reviews if r["name"] == "Namuna (demo)")
    assert sample["text"] == getattr(Review.objects.get(source_note=REVIEW_MARK), f"text_{lang}")

    media = client.get(f"{BASE}/product?lang={lang}").json()["media"]
    sample_photo = next(m for m in media if m["title"] == MEDIA_FIELDS[f"title_{lang}"])
    assert sample_photo["kind"] == "image"
    assert sample_photo["url"].startswith(f"{django_settings.MEDIA_URL}product/namuna-rasm")
    served = client.get(sample_photo["url"])
    assert served.status_code == 200
    assert b"".join(served.streaming_content) == DEMO_PHOTO.read_bytes()


def test_remove_deletes_only_the_examples(existing_content, media_root):
    run()
    photo = demo_rows()["media"].get().file.name
    out = run("--remove")
    assert "removed" in out
    assert {key: qs.count() for key, qs in demo_rows().items()} == {
        "article": 0,
        "review": 0,
        "faq": 0,
        "media": 0,
    }
    assert not default_storage.exists(photo)
    # everything the admin had before is still there, file included
    for row in existing_content.values():
        assert type(row).objects.filter(pk=row.pk).exists()
    assert default_storage.exists(existing_content["media"].file.name)
    assert counts() == {"article": 1, "review": 1, "faq": 1, "media": 1}
    # a second --remove has nothing left to delete
    assert "nothing to remove" in run("--remove")


def test_prices_and_contacts_are_never_filled(db):
    product = Product.main()
    ProductVariant.objects.create(
        product=product, sku="MF-45", title_uz="45", title_ru="45", capsules=45
    )
    out = run()
    assert ProductVariant.objects.get(sku="MF-45").price is None
    site = SiteSettings.objects.filter(pk=1).first()
    assert site is None or (site.phone, site.telegram) == ("", "")
    assert "Настройки сайта" in out and "Варианты продукта" in out
    assert "MF-45" in out


def test_output_says_where_each_example_shows(existing_content):
    out = run("--site-url", "http://192.168.1.8:8081/")
    site = "http://192.168.1.8:8081"
    for path in (
        "/articles/namuna-maqola",
        "/ru/articles/namuna-maqola",
        "/megafertil#reviews",
        "/ru/megafertil#reviews",
        "/faq",
        "/ru/faq",
        "/megafertil#photos",
        "/ru/megafertil#photos",
    ):
        assert f"{site}{path}" in out
    assert "/admin/website/article/" in out
    # uz: the sample is the only published Uzbek FAQ entry, so the home page shows it too
    assert "position 1 of 1" in out and "position 2 of 2" in out
    assert "--remove" in out


def test_output_lists_kb_entries_still_waiting_for_uzbek_approval(db):
    KBEntry.objects.create(
        number=9,
        section="s",
        question_ru="В?",
        answer_ru="О.",
        question_uz="S?",
        answer_uz="J.",
        uz_status=UzStatus.APPROVED,
    )
    KBEntry.objects.create(
        number=616, section="s", question_ru="В?", answer_ru="О.", uz_status=UzStatus.DRAFT
    )
    out = run()
    hint = out[out.index("Uzbek site") :]
    faq_line = next(line for line in hint.splitlines() if line.strip().startswith("FAQ"))
    numbers = {int(n) for n in re.findall(r"Q(\d+)", faq_line)}
    assert 616 in numbers and 9 not in numbers  # Q9 is approved in Uzbek already
    assert "not in the KB" in hint  # the other source entries are not ingested here
    assert "seed_website_demo --approve" in hint


def test_shipped_photo_is_the_client_photo():
    original = Path(django_settings.REPO_ROOT) / "web/public/img/product" / DEMO_PHOTO.name
    if not original.exists():
        pytest.skip("web/ is not part of this checkout (CRM image)")
    assert DEMO_PHOTO.read_bytes() == original.read_bytes()


class FakeMinio:
    """Just enough of the minio client for `core.storage.MinioMediaStorage`."""

    def __init__(self):
        self.objects: dict[str, tuple[bytes, str]] = {}

    def put_object(self, bucket, name, data, length, content_type):
        self.objects[name] = (data.read(), content_type)

    def _missing(self, name):
        return S3Error(None, "NoSuchKey", "missing", name, "", "")

    def stat_object(self, bucket, name):
        if name not in self.objects:
            raise self._missing(name)
        return SimpleNamespace(size=len(self.objects[name][0]))

    def get_object(self, bucket, name):
        if name not in self.objects:
            raise self._missing(name)
        data, content_type = self.objects[name]
        return SimpleNamespace(
            read=lambda: data,
            headers={"Content-Type": content_type},
            close=lambda: None,
            release_conn=lambda: None,
        )

    def remove_object(self, bucket, name):
        self.objects.pop(name, None)


def test_photo_goes_to_minio_as_webp_in_the_compose_stack(settings):
    """The compose stack stores uploads in MinIO; the slim image has no .webp mimetype."""
    settings.STORAGES = {
        "default": {"BACKEND": "core.storage.MinioMediaStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
    fake = FakeMinio()
    default_storage._client = fake  # set on the MinioMediaStorage behind the lazy object
    run()
    name = demo_rows()["media"].get().file.name
    assert fake.objects[name] == (DEMO_PHOTO.read_bytes(), "image/webp")
    served = Client().get(f"/media/{name}")
    assert served.status_code == 200 and served["Content-Type"] == "image/webp"
    run()
    assert list(fake.objects) == [name]  # not uploaded twice
    run("--remove")
    assert fake.objects == {}
