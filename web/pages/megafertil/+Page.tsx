// Product page — TZ §7 items 1–15 in that order. Sections 1–6 are admin-approved KB
// text; 7 the published FAQ; 8–12 render only when the client uploaded the material
// (photos, video, certificates) or a review was verified; 13–15 the three CTAs.
// The hero mirrors the home page (photo on the left, bleeding to the edge); the story's
// mechanism band is the page's one full-bleed ink section; rhythm varies per section.
import { m } from "motion/react";
import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { useData } from "vike-react/useData";
import { usePageContext } from "vike-react/usePageContext";
import { Link } from "#src/components/Link";
import { Reveal } from "#src/components/Reveal";
import { Section } from "#src/components/Section";
import { Faq } from "#src/components/content/Faq";
import { PackCards } from "#src/components/content/PackCards";
import { SectionText } from "#src/components/content/SectionText";
import { TrustBlock } from "#src/components/content/TrustBlock";
import { ProductPhoto, type ProductPhotoName } from "#src/components/content/ProductPhoto";
import { ProductStory, byKind } from "#src/components/content/ProductStory";
import type { ProductMedia, SectionKey } from "#src/lib/api";
import { track } from "#src/lib/attribution";
import { HeroPhoto } from "#src/motion/HeroPhoto";
import { heroInitial, heroItem, heroList } from "#src/motion/tokens";
import type { Locale } from "#src/lib/locale";
import type { Data } from "./+data";

// TZ §7 order; the product story (approved KB blocks) sits between "goal" and the
// composition. The old "components" section is shown only while no component block exists.
const BEFORE_STORY: SectionKey[] = ["what", "who", "goal"];
const AFTER_STORY: SectionKey[] = ["composition", "components", "usage"];
const HERO_PHOTO: ProductPhotoName = "megafertil-180-front";

const CLIENT_PHOTOS: { name: ProductPhotoName; altKey: string }[] = [
  { name: "megafertil-180-front", altKey: "product.photos.front" },
  { name: "megafertil-180-lifestyle", altKey: "product.photos.lifestyle180" },
  { name: "megafertil-45-lifestyle", altKey: "product.photos.lifestyle45" },
];

/** The photo grid for `count` photos. Every photo, a client shot or a portrait upload,
 * fills the same 4:3 box (object-cover), so rows line up. Three in a row from sm when the
 * count divides by three, otherwise pairs; where it sits in pairs (a phone, always) an odd
 * count gives the first photo the whole row, so no cell is left empty. */
function galleryLayout(count: number) {
  const threeUp = count % 3 === 0;
  const leadSpans = count % 2 === 1;
  const isLead = (i: number) => i === 0 && leadSpans;
  return {
    grid: "grid grid-cols-2 gap-3 md:gap-5" + (threeUp ? " sm:grid-cols-3" : ""),
    cell: (i: number) => "photo aspect-[4/3] h-auto w-full" + (isLead(i) ? " col-span-2" + (threeUp ? " sm:col-span-1" : "") : ""),
    sizes: (i: number) => {
      const phone = isLead(i) ? "100vw" : "50vw";
      if (threeUp) return `(min-width: 640px) 33vw, ${phone}`;
      return isLead(i) ? "(min-width: 1200px) 1136px, 100vw" : "(min-width: 768px) 48vw, 50vw";
    },
  };
}

export default function Page() {
  const { t } = useTranslation();
  const { product, faq, reviews, settings } = useData<Data>();
  const { locale: pageLocale, isHydration } = usePageContext();
  const locale = pageLocale as Locale;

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
  const galleryPhotos = CLIENT_PHOTOS.filter((photo) => photo.name !== HERO_PHOTO);
  const gallery = galleryLayout(galleryPhotos.length + images.length);
  const facts = [
    { label: t("product.facts.maker"), value: t("brand.maker") },
    ...(product.variants.length
      ? [
          {
            label: t("product.facts.packs"),
            value: product.variants.map((v) => v.title).join(" · "),
          },
        ]
      : []),
    { label: t("product.facts.form"), value: t("product.facts.formValue") },
  ];

  return (
    <>
      {/* 1 — name, positioning, photo: photo left bleeding to the edge, text right; the
          tagline, CTAs and facts ship visible and stagger in only after a client-side navigation */}
      <section className="overflow-x-clip pt-8 pb-6 md:pt-0 md:pb-4">
        <div className="container-page grid gap-8 md:grid-cols-12 md:items-center md:gap-12">
          <figure className="order-1 md:col-span-6 md:-ml-[max(2rem,calc((100vw-1200px)/2+2rem))]">
            <HeroPhoto className="rounded-[var(--radius-photo)] md:rounded-l-none">
              <ProductPhoto
                name={HERO_PHOTO}
                crop="4x3"
                desktopCrop="1x1"
                alt={t("product.photos.front")}
                sizes="(min-width: 768px) 55vw, 100vw"
                priority
                className="aspect-[4/3] h-auto w-full object-cover md:aspect-square"
              />
            </HeroPhoto>
          </figure>
          <div className="order-2 md:col-span-6 md:py-16">
            <p className="text-sm font-semibold text-muted">{t("brand.maker")}</p>
            <h1 className="display-1 mt-3 max-w-[12ch]">{product.name}</h1>
            <m.div variants={heroList} initial={heroInitial(isHydration)} animate="shown">
              <m.p className="lead mt-6 max-w-[38ch]" variants={heroItem}>
                {t("brand.tagline")}
              </m.p>
              <m.div className="mt-8 flex flex-col items-start gap-4 sm:flex-row sm:items-center sm:gap-6" variants={heroItem}>
                <Link href="/order" className="btn-primary">
                  {t("cta.order")}
                </Link>
                <Link href="/test" className="link">
                  {t("cta.test")}
                </Link>
              </m.div>
              <m.dl className="mt-10 grid grid-cols-2 gap-x-6 gap-y-4 border-t border-line pt-6 sm:grid-cols-3" variants={heroItem}>
                {facts.map((f) => (
                  <div key={f.label}>
                    <dt className="text-sm text-muted">{f.label}</dt>
                    <dd className="mt-0.5 text-base font-semibold text-ink">{f.value}</dd>
                  </div>
                ))}
              </m.dl>
            </m.div>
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
        <Section key={section.key} id={section.key} title={t(`product.sections.${section.key}`)} layout={section.key === "who" ? "stack" : "split"} space={section.key === "what" ? "base" : "tight"}>
          <Reveal>
            {section.key === "what" && <SectionText text={section.text} className="lead max-w-[54ch]" />}
            {section.key === "who" && <SectionText text={section.text} columns className="text-lg" />}
            {section.key === "goal" && <SectionText text={section.text} className="max-w-[58ch] text-lg" />}
          </Reveal>
        </Section>
      ))}

      {/* the product story: how it works, components, comparison, audience, course */}
      <ProductStory blocks={product.blocks} />

      {/* 4–6 — composition, (components while no blocks exist), usage */}
      {after.map((section) => (
        <Section key={section.key} id={section.key} title={t(`product.sections.${section.key}`)} layout={section.key === "composition" ? "stack" : "split"} space="tight">
          <Reveal>
            <SectionText
              text={section.text}
              labelled={section.key === "components"}
              columns={section.key === "composition"}
              className={section.key === "composition" ? "text-lg" : "max-w-[58ch] text-lg"}
            />
          </Reveal>
        </Section>
      ))}

      {/* packs (TZ §14 entry point) */}
      <Section title={t("product.packs.title")} intro={t("home.packs.intro")} space="base">
        <Reveal>
          <PackCards variants={product.variants} settings={settings} />
        </Reveal>
      </Section>

      {/* 7 — FAQ, once entries are published in this language */}
      {faq.length > 0 && (
        <Section id="faq" title={t("product.sections.faq")} layout="split" space="tight">
          <Faq items={faq.slice(0, 6)} emptyText={t("faq.empty")} />
          {faq.length > 6 && (
            <p className="mt-8">
              <Link href="/faq" className="link">
                {t("home.faqTeaser.all")}
              </Link>
            </p>
          )}
        </Section>
      )}

      {/* 8 — photos (the hero shot is not repeated): client shots and uploads in one even grid */}
      <Section id="photos" title={t("product.sections.photos")} space="tight">
        <div className={gallery.grid} data-testid="photo-gallery">
          {galleryPhotos.map((photo, i) => (
            <ProductPhoto
              key={photo.name}
              name={photo.name}
              alt={t(photo.altKey)}
              sizes={gallery.sizes(i)}
              className={gallery.cell(i)}
            />
          ))}
          {images.map((m, i) => (
            <img key={m.url} src={m.url} alt={m.title} loading="lazy" className={gallery.cell(galleryPhotos.length + i)} />
          ))}
        </div>
      </Section>

      {/* 9 — video, only when uploaded */}
      {videos.length > 0 && (
        <Section id="video" title={t("product.sections.video")} space="tight">
          <div className="grid gap-4 md:grid-cols-2">
            {videos.map((m) => (
              <video key={m.url} controls preload="metadata" className="photo w-full bg-band" title={m.title}>
                <source src={m.url} />
              </video>
            ))}
          </div>
        </Section>
      )}

      {/* 10 — certificates, only when uploaded */}
      {certificates.length > 0 && (
        <Section id="certificates" title={t("product.sections.certificates")} space="tight">
          <ul className="grid gap-3 sm:grid-cols-2 md:grid-cols-3">
            {certificates.map((m) => (
              <li key={m.url}>
                <a href={m.url} target="_blank" rel="noopener" className="card block p-5 font-semibold text-accent transition-colors duration-150 hover:border-ink">
                  {m.title || t("product.sections.certificates")}
                </a>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {/* 11–12 — verified reviews and stories, only when they exist */}
      {reviews.length > 0 && (
        <Section id="reviews" title={t("product.sections.reviews")} intro={t("product.verifiedOnly")} space="tight">
          <ul className="grid gap-4 md:grid-cols-2">
            {reviews.map((r) => (
              <li key={r.id} className="card p-6">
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

      <section aria-label={t("trust.label")} className="py-6 md:py-10">
        <div className="container-page">
          <TrustBlock media={product.media} reviews={reviews} />
        </div>
      </section>

      {/* 13–15 — CTAs */}
      <Section space="base">
        <div className="max-w-[62ch]">
          <h2 className="display-2">{t("product.cta.title")}</h2>
          <p className="mt-5 text-lg text-ink-soft">{t("product.cta.text")}</p>
          <div className="mt-8 flex flex-col gap-4 sm:flex-row sm:items-center sm:gap-6">
            <Link href="/test" className="btn-primary">
              {t("cta.test")}
            </Link>
            <Link href="/consultation" className="btn-secondary">
              {t("cta.consult")}
            </Link>
            <Link href="/order" className="link whitespace-nowrap">
              {t("cta.order")}
            </Link>
          </div>
        </div>
      </Section>
    </>
  );
}
