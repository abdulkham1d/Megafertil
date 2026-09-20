// Product page — TZ §7 items 1–15 in that order. Sections 1–6 are admin-approved KB
// text; 7 the published FAQ; 8–12 render only when the client uploaded the material
// (photos, video, certificates) or a review was verified; 13–15 the three CTAs.
import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { useData } from "vike-react/useData";
import { usePageContext } from "vike-react/usePageContext";
import { Link } from "#src/components/Link";
import { Section } from "#src/components/Section";
import { Faq } from "#src/components/content/Faq";
import { PackCards } from "#src/components/content/PackCards";
import { SectionText } from "#src/components/content/SectionText";
import { TrustBlock } from "#src/components/content/TrustBlock";
import { ProductPhoto, type ProductPhotoName } from "#src/components/content/ProductPhoto";
import { ProductStory, byKind } from "#src/components/content/ProductStory";
import type { ProductMedia, SectionKey } from "#src/lib/api";
import { track } from "#src/lib/attribution";
import type { Locale } from "#src/lib/locale";
import type { Data } from "./+data";

// TZ §7 order; the product story (approved KB blocks) sits between "goal" and the
// composition. The old "components" section is shown only while no component block exists.
const BEFORE_STORY: SectionKey[] = ["what", "who", "goal"];
const AFTER_STORY: SectionKey[] = ["composition", "components", "usage"];

const CLIENT_PHOTOS: { name: ProductPhotoName; altKey: string }[] = [
  { name: "megafertil-180-front", altKey: "product.photos.front" },
  { name: "megafertil-180-lifestyle", altKey: "product.photos.lifestyle180" },
  { name: "megafertil-45-lifestyle", altKey: "product.photos.lifestyle45" },
];

export default function Page() {
  const { t } = useTranslation();
  const { product, faq, reviews, settings } = useData<Data>();
  const locale = usePageContext().locale as Locale;

  useEffect(() => {
    track("viewed_product", locale, "/megafertil");
  }, [locale]);

  const hasComponentBlocks = byKind(product.blocks, "component").length > 0;
  const pick = (keys: SectionKey[]) =>
    keys
      .filter((key) => !(key === "components" && hasComponentBlocks))
      .map((key) => product.sections.find((s) => s.key === key))
      .filter((s): s is NonNullable<typeof s> => Boolean(s));
  const before = pick(BEFORE_STORY);
  const after = pick(AFTER_STORY);
  const sections = [...before, ...after];
  const mediaOf = (kind: ProductMedia["kind"]) => product.media.filter((m) => m.kind === kind);
  const images = mediaOf("image");
  const videos = mediaOf("video");
  const certificates = mediaOf("certificate");

  return (
    <>
      {/* 1 — name, positioning, photo (hero stack: maker, name, tagline, CTAs) */}
      <section className="bg-surface">
        <div className="container-page grid items-center gap-8 py-8 md:grid-cols-12 md:gap-10 md:py-16">
          <div className="order-2 md:order-1 md:col-span-7">
            <p className="text-sm font-semibold text-muted">{t("brand.maker")}</p>
            <h1 className="display-1 mt-2">{product.name}</h1>
            <p className="lead mt-5 max-w-[46ch]">{t("brand.tagline")}</p>
            <div className="mt-7 flex flex-col gap-3 sm:flex-row md:mt-9">
              <Link href="/order" className="btn-primary">{t("cta.order")}</Link>
              <Link href="/test" className="btn-secondary">{t("cta.test")}</Link>
            </div>
          </div>
          <div className="order-1 md:order-2 md:col-span-5">
            <ProductPhoto
              name="megafertil-180-lifestyle"
              alt={t("product.photos.lifestyle180")}
              sizes="(min-width: 768px) 42vw, 100vw"
              priority
              className="mx-auto h-auto w-full max-w-md rounded-[var(--radius-card)] object-cover md:max-w-none"
              style={{ aspectRatio: "4 / 3", objectPosition: "center 45%" }}
            />
          </div>
        </div>
      </section>

      {sections.length === 0 && (
        <Section>
          <p className="text-muted">{t("product.pending")}</p>
        </Section>
      )}

      {/* 2–3 — approved sections before the story, each in its own layout family */}
      {before.map((section) => (
        <Section key={section.key} id={section.key} title={t(`product.sections.${section.key}`)} tone={section.key === "who" ? "tinted" : "plain"}>
          {section.key === "what" && <SectionText text={section.text} className="lead max-w-[62ch]" />}
          {section.key === "who" && <SectionText text={section.text} columns className="text-lg" />}
          {section.key === "goal" && (
            <div className="band">
              <SectionText text={section.text} className="max-w-[62ch] text-lg" />
            </div>
          )}
        </Section>
      ))}

      {/* the product story: how it works, components, comparison, audience, course */}
      <ProductStory blocks={product.blocks} />

      {/* 4–6 — composition, (components while no blocks exist), usage */}
      {after.map((section, i) => (
        <Section key={section.key} id={section.key} title={t(`product.sections.${section.key}`)} tone={i % 2 === 0 ? "tinted" : "plain"}>
          <SectionText text={section.text} labelled={section.key === "components"} columns={section.key === "composition"} className="max-w-3xl text-lg" />
        </Section>
      ))}

      {/* packs (TZ §14 entry point) */}
      <Section title={t("product.packs.title")} tone="tinted">
        <PackCards variants={product.variants} settings={settings} />
      </Section>

      {/* 7 — FAQ, once entries are published in this language */}
      {faq.length > 0 && (
        <Section id="faq" title={t("product.sections.faq")}>
          <div className="max-w-3xl">
            <Faq items={faq.slice(0, 6)} emptyText={t("faq.empty")} />
            {faq.length > 6 && (
              <Link href="/faq" className="btn-ghost mt-4">
                {t("home.faqTeaser.all")}
              </Link>
            )}
          </div>
        </Section>
      )}

      {/* 8 — photos (the hero shot is not repeated) */}
      <Section id="photos" title={t("product.sections.photos")} tone="tinted">
        <div className="grid grid-cols-2 gap-3 md:gap-5">
          {CLIENT_PHOTOS.filter((photo) => photo.name !== "megafertil-180-lifestyle").map((photo) => (
            <ProductPhoto
              key={photo.name}
              name={photo.name}
              alt={t(photo.altKey)}
              sizes="(min-width: 768px) 48vw, 50vw"
              className="h-auto w-full rounded-[var(--radius-card)] object-cover"
              style={{ aspectRatio: "4 / 3" }}
            />
          ))}
          {images.map((m) => (
            <img key={m.url} src={m.url} alt={m.title} loading="lazy" className="h-auto w-full rounded-[var(--radius-card)] object-cover" style={{ aspectRatio: "3 / 4" }} />
          ))}
        </div>
      </Section>

      {/* 9 — video, only when uploaded */}
      {videos.length > 0 && (
        <Section id="video" title={t("product.sections.video")}>
          <div className="grid gap-4 md:grid-cols-2">
            {videos.map((m) => (
              <video key={m.url} controls preload="metadata" className="w-full rounded-[var(--radius-card)] bg-ink" title={m.title}>
                <source src={m.url} />
              </video>
            ))}
          </div>
        </Section>
      )}

      {/* 10 — certificates, only when uploaded */}
      {certificates.length > 0 && (
        <Section id="certificates" title={t("product.sections.certificates")} tone="tinted">
          <ul className="grid gap-3 sm:grid-cols-2 md:grid-cols-3">
            {certificates.map((m) => (
              <li key={m.url}>
                <a href={m.url} target="_blank" rel="noopener" className="card block p-5 font-medium text-brand-700 hover:border-brand-300">
                  {m.title || t("product.sections.certificates")}
                </a>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {/* 11–12 — verified reviews and stories, only when they exist */}
      {reviews.length > 0 && (
        <Section id="reviews" title={t("product.sections.reviews")} intro={t("product.verifiedOnly")}>
          <ul className="grid gap-4 md:grid-cols-2">
            {reviews.map((r) => (
              <li key={r.id} className="card p-5">
                <p className="text-ink-soft">{r.text}</p>
                <p className="mt-3 text-sm font-semibold">
                  {r.name}
                  {r.city ? `, ${r.city}` : ""}
                </p>
              </li>
            ))}
          </ul>
        </Section>
      )}

      <Section title={t("home.trust.title")} tone="tinted">
        <TrustBlock media={product.media} reviews={reviews} />
      </Section>

      {/* 13–15 — CTAs */}
      <Section>
        <div className="card bg-brand-800 p-6 text-white md:p-10">
          <h2 className="text-2xl font-bold text-white md:text-3xl">{t("product.cta.title")}</h2>
          <p className="mt-2 max-w-[60ch] text-brand-100">{t("product.cta.text")}</p>
          <div className="mt-6 flex flex-col gap-3 sm:flex-row">
            <Link href="/test" className="btn-primary !bg-white !text-brand-800 hover:!bg-brand-50">{t("cta.test")}</Link>
            <Link href="/consultation" className="btn-secondary !border-brand-300 !text-white hover:!bg-brand-700">{t("cta.consult")}</Link>
            <Link href="/order" className="btn-ghost !text-white hover:!bg-brand-700">{t("cta.order")}</Link>
          </div>
        </div>
      </Section>
    </>
  );
}
