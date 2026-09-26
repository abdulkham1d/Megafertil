"""Admin-editable website content (TZ §7, §8, §16, §20). Every text exists in uz and ru;
nothing is shown on the site unless it is published/approved/verified here."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from website.html import clean_article_html

APPROVAL_FIELDS = ["approved", "approved_by", "approved_at"]


def void_approval_on_edit(obj: models.Model, signed_fields: tuple[str, ...], update_fields):
    """An approval covers exactly the text and sources a person signed (rule 7), as the
    free test definition's checksum does: saving an approved row with any of those fields
    changed voids it. Approving in the same save as the edit (the admin checkbox) keeps it.
    Returns the update_fields to pass on."""
    if obj.pk is None or not obj.approved:
        return update_fields
    if update_fields is not None and not set(update_fields) & set(signed_fields):
        return update_fields
    old = type(obj).objects.filter(pk=obj.pk).values("approved", *signed_fields).first()
    if old is None or not old["approved"]:
        return update_fields
    if all(old[name] == getattr(obj, name) for name in signed_fields):
        return update_fields
    obj.approved, obj.approved_by, obj.approved_at = False, None, None
    return None if update_fields is None else [*update_fields, *APPROVAL_FIELDS]


class SiteSettings(models.Model):
    """One row: contacts, delivery terms, the order note. `load()` creates it."""

    brand_name_uz = models.CharField(_("brand name (uz)"), max_length=80, default="MegaFertil")
    brand_name_ru = models.CharField(_("brand name (ru)"), max_length=80, default="MegaFertil")
    phone = models.CharField(_("contact phone"), max_length=32, blank=True)
    telegram = models.CharField(_("Telegram link"), max_length=200, blank=True)
    delivery_text_uz = models.TextField(_("delivery terms (uz)"), blank=True)
    delivery_text_ru = models.TextField(_("delivery terms (ru)"), blank=True)
    order_note_uz = models.TextField(_("order note (uz)"), blank=True)
    order_note_ru = models.TextField(_("order note (ru)"), blank=True)
    currency = models.CharField(_("currency"), max_length=8, default="UZS")
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("site settings")
        verbose_name_plural = _("site settings")

    def __str__(self) -> str:
        return "MegaFertil"

    @classmethod
    def load(cls) -> "SiteSettings":
        obj, _created = cls.objects.get_or_create(pk=1)
        return obj

    def text(self, field: str, lang: str) -> str:
        return getattr(self, f"{field}_{lang}") or getattr(self, f"{field}_ru")


class Product(models.Model):
    slug = models.SlugField(_("slug"), unique=True, default="megafertil")
    name = models.CharField(_("name"), max_length=120, default="Mega Fertile Premium")
    active = models.BooleanField(_("active"), default=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("product")
        verbose_name_plural = _("products")

    def __str__(self) -> str:
        return self.name

    @classmethod
    def main(cls) -> "Product":
        obj, _created = cls.objects.get_or_create(slug="megafertil")
        return obj


class SectionKey(models.TextChoices):
    """TZ §7 items 1–6; the text of each is client-approved data, never site copy."""

    WHAT = "what", _("What is it")
    WHO = "who", _("For whom")
    GOAL = "goal", _("Purpose")
    COMPOSITION = "composition", _("Composition")
    COMPONENTS = "components", _("Component properties")
    USAGE = "usage", _("How to take")


class ProductSection(models.Model):
    product = models.ForeignKey(
        Product, verbose_name=_("product"), on_delete=models.CASCADE, related_name="sections"
    )
    key = models.CharField(_("section"), max_length=20, choices=SectionKey.choices)
    text_uz = models.TextField(_("text (uz)"), blank=True)
    text_ru = models.TextField(_("text (ru)"), blank=True)
    source_kb = models.PositiveIntegerField(_("source KB entry"), null=True, blank=True)
    approved = models.BooleanField(_("approved"), default=False)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("approved by"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    approved_at = models.DateTimeField(_("approved at"), null=True, blank=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("product section")
        verbose_name_plural = _("product sections")
        constraints = [
            models.UniqueConstraint(fields=("product", "key"), name="productsection_unique_key")
        ]
        ordering = ("id",)
        permissions = [("approve_productsection", "Can approve product texts")]

    SIGNED_FIELDS = ("text_uz", "text_ru", "source_kb")

    def __str__(self) -> str:
        return f"{self.product} · {self.get_key_display()}"

    def save(self, *args, **kwargs):
        kwargs["update_fields"] = void_approval_on_edit(
            self, self.SIGNED_FIELDS, kwargs.get("update_fields")
        )
        super().save(*args, **kwargs)

    def approve(self, user) -> None:
        self.approved = True
        self.approved_by = user
        self.approved_at = timezone.now()
        self.save(update_fields=["approved", "approved_by", "approved_at", "updated_at"])


class BlockKind(models.TextChoices):
    """Product storytelling blocks (design iteration 2026-09-20): how it works, what each
    component does, folic acid vs Quatrefolic, men / women / couples, the course, safety.
    Every block is verbatim KB text with its source numbers, approved by the client."""

    MECHANISM = "mechanism", _("How it works")
    COMPONENT = "component", _("Component")
    COMPARISON = "comparison", _("Comparison")
    AUDIENCE = "audience", _("Audience")
    COURSE = "course", _("Course")
    SAFETY = "safety", _("Safety")


class ProductBlockQuerySet(models.QuerySet):
    def approved(self):
        return self.filter(approved=True, active=True)


class ProductBlock(models.Model):
    product = models.ForeignKey(
        Product, verbose_name=_("product"), on_delete=models.CASCADE, related_name="blocks"
    )
    kind = models.CharField(_("kind"), max_length=20, choices=BlockKind.choices)
    slug = models.SlugField(_("slug"), max_length=40)
    order = models.PositiveSmallIntegerField(_("order"), default=0)
    title_uz = models.CharField(_("title (uz)"), max_length=120, blank=True)
    title_ru = models.CharField(_("title (ru)"), max_length=120, blank=True)
    text_uz = models.TextField(_("text (uz)"), blank=True)
    text_ru = models.TextField(_("text (ru)"), blank=True)
    source_kb = models.JSONField(_("source KB entries"), default=list, blank=True)
    review_note = models.TextField(_("review note"), blank=True)
    approved = models.BooleanField(_("approved"), default=False)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("approved by"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    approved_at = models.DateTimeField(_("approved at"), null=True, blank=True)
    active = models.BooleanField(_("active"), default=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    objects = ProductBlockQuerySet.as_manager()

    class Meta:
        verbose_name = _("product block")
        verbose_name_plural = _("product blocks")
        constraints = [
            models.UniqueConstraint(fields=("product", "slug"), name="productblock_unique_slug")
        ]
        ordering = ("order", "id")
        permissions = [("approve_productblock", "Can approve product blocks")]

    SIGNED_FIELDS = ("title_uz", "title_ru", "text_uz", "text_ru", "source_kb")

    def __str__(self) -> str:
        return f"{self.get_kind_display()} · {self.title_ru or self.slug}"

    def save(self, *args, **kwargs):
        kwargs["update_fields"] = void_approval_on_edit(
            self, self.SIGNED_FIELDS, kwargs.get("update_fields")
        )
        super().save(*args, **kwargs)

    def clean(self) -> None:
        # the admin edits source_kb as raw JSON: keep it a list of KB numbers
        if not isinstance(self.source_kb, list) or not all(
            isinstance(n, int) and not isinstance(n, bool) and n > 0 for n in self.source_kb
        ):
            raise ValidationError({"source_kb": _("Must be a list of KB entry numbers.")})

    def title(self, lang: str) -> str:
        return getattr(self, f"title_{lang}") or self.title_ru

    def text(self, lang: str) -> str:
        return getattr(self, f"text_{lang}") or self.text_ru

    def approve(self, user) -> None:
        self.approved = True
        self.approved_by = user
        self.approved_at = timezone.now()
        self.save(update_fields=["approved", "approved_by", "approved_at", "updated_at"])


class ProductVariant(models.Model):
    product = models.ForeignKey(
        Product, verbose_name=_("product"), on_delete=models.CASCADE, related_name="variants"
    )
    sku = models.CharField(_("SKU"), max_length=40, unique=True)
    title_uz = models.CharField(_("title (uz)"), max_length=120)
    title_ru = models.CharField(_("title (ru)"), max_length=120)
    capsules = models.PositiveIntegerField(_("capsules"))
    price = models.DecimalField(_("price"), max_digits=12, decimal_places=0, null=True, blank=True)
    old_price = models.DecimalField(
        _("old price"), max_digits=12, decimal_places=0, null=True, blank=True
    )
    active = models.BooleanField(_("active"), default=True)
    order = models.PositiveSmallIntegerField(_("order"), default=0)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("product variant")
        verbose_name_plural = _("product variants")
        ordering = ("order", "id")

    def __str__(self) -> str:
        return f"{self.sku} ({self.capsules})"

    def title(self, lang: str) -> str:
        return getattr(self, f"title_{lang}") or self.title_ru


class MediaKind(models.TextChoices):
    IMAGE = "image", _("Photo")
    VIDEO = "video", _("Video")
    CERTIFICATE = "certificate", _("Certificate / document")


class ProductMedia(models.Model):
    product = models.ForeignKey(
        Product, verbose_name=_("product"), on_delete=models.CASCADE, related_name="media"
    )
    kind = models.CharField(_("kind"), max_length=12, choices=MediaKind.choices)
    file = models.FileField(_("file"), upload_to="product/")
    title_uz = models.CharField(_("title (uz)"), max_length=200, blank=True)
    title_ru = models.CharField(_("title (ru)"), max_length=200, blank=True)
    order = models.PositiveSmallIntegerField(_("order"), default=0)
    published = models.BooleanField(_("published"), default=False)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("product media")
        verbose_name_plural = _("product media")
        ordering = ("kind", "order", "id")

    def __str__(self) -> str:
        return f"{self.get_kind_display()} #{self.pk}"

    def title(self, lang: str) -> str:
        return getattr(self, f"title_{lang}") or self.title_ru


class FAQ(models.Model):
    question_uz = models.TextField(_("question (uz)"), blank=True)
    answer_uz = models.TextField(_("answer (uz)"), blank=True)
    question_ru = models.TextField(_("question (ru)"), blank=True)
    answer_ru = models.TextField(_("answer (ru)"), blank=True)
    source_kb = models.PositiveIntegerField(_("source KB entry"), null=True, blank=True)
    order = models.PositiveSmallIntegerField(_("order"), default=0)
    published_uz = models.BooleanField(_("published (uz)"), default=False)
    published_ru = models.BooleanField(_("published (ru)"), default=False)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("FAQ entry")
        verbose_name_plural = _("FAQ entries")
        ordering = ("order", "id")

    def __str__(self) -> str:
        return (self.question_ru or self.question_uz)[:80]

    def published_in(self, lang: str) -> bool:
        return bool(getattr(self, f"published_{lang}") and getattr(self, f"question_{lang}"))


class ArticleCategory(models.TextChoices):
    """TZ §16 content centre categories."""

    MALE = "male", _("Male fertility")
    FEMALE = "female", _("Female fertility")
    PREPARATION = "preparation", _("Preparing for conception")
    LIFESTYLE = "lifestyle", _("Lifestyle")
    NUTRITION = "nutrition", _("Nutrition")
    SLEEP = "sleep", _("Sleep")
    STRESS = "stress", _("Stress")
    ACTIVITY = "activity", _("Physical activity")
    QUESTIONS = "questions", _("Answers to common questions")
    EXPERT = "expert", _("Expert articles")
    VIDEO = "video", _("Video")


class Article(models.Model):
    slug = models.SlugField(_("slug"), max_length=120, unique=True)
    category = models.CharField(_("category"), max_length=20, choices=ArticleCategory.choices)
    title_uz = models.CharField(_("title (uz)"), max_length=200, blank=True)
    title_ru = models.CharField(_("title (ru)"), max_length=200, blank=True)
    lead_uz = models.TextField(_("lead (uz)"), blank=True)
    lead_ru = models.TextField(_("lead (ru)"), blank=True)
    body_uz = models.TextField(_("body (uz, HTML)"), blank=True)
    body_ru = models.TextField(_("body (ru, HTML)"), blank=True)
    meta_description_uz = models.CharField(_("meta description (uz)"), max_length=300, blank=True)
    meta_description_ru = models.CharField(_("meta description (ru)"), max_length=300, blank=True)
    cover = models.ImageField(_("cover"), upload_to="articles/", blank=True)
    author = models.CharField(_("author"), max_length=120, blank=True)
    published_uz = models.BooleanField(_("published (uz)"), default=False)
    published_ru = models.BooleanField(_("published (ru)"), default=False)
    published_at = models.DateTimeField(_("published at"), default=timezone.now)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("article")
        verbose_name_plural = _("articles")
        ordering = ("-published_at", "-id")

    def __str__(self) -> str:
        return self.title_ru or self.title_uz or self.slug

    def save(self, *args, **kwargs):
        # Bodies are HTML from the admin; sanitised on every save (website/html.py).
        self.body_uz = clean_article_html(self.body_uz)
        self.body_ru = clean_article_html(self.body_ru)
        super().save(*args, **kwargs)

    def published_in(self, lang: str) -> bool:
        return bool(getattr(self, f"published_{lang}") and getattr(self, f"title_{lang}"))


class Review(models.Model):
    """Customer reviews are never shown unless an admin marked them verified (TZ §8)."""

    name = models.CharField(_("name"), max_length=120)
    city = models.CharField(_("city"), max_length=120, blank=True)
    text_uz = models.TextField(_("text (uz)"), blank=True)
    text_ru = models.TextField(_("text (ru)"), blank=True)
    rating = models.PositiveSmallIntegerField(_("rating"), default=5)
    source_note = models.CharField(_("source / proof"), max_length=300, blank=True)
    verified = models.BooleanField(_("verified"), default=False, db_index=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("verified by"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    verified_at = models.DateTimeField(_("verified at"), null=True, blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("review")
        verbose_name_plural = _("reviews")
        ordering = ("-created_at",)
        permissions = [("verify_review", "Can verify customer reviews")]

    def __str__(self) -> str:
        return f"{self.name} ({self.rating})"

    def verify(self, user) -> None:
        self.verified = True
        self.verified_by = user
        self.verified_at = timezone.now()
        self.save(update_fields=["verified", "verified_by", "verified_at", "updated_at"])

    def text(self, lang: str) -> str:
        return getattr(self, f"text_{lang}") or self.text_ru or self.text_uz
