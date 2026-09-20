// Home (TZ §3): split hero with the real product photo and two CTAs, then one composed
// block per job. Layout families never repeat: split hero → photo + rows → tinted band
// → numbered grid → asymmetric offer cards → typographic band → accordion.
import { useTranslation } from "react-i18next";
import { useData } from "vike-react/useData";
import { Link } from "#src/components/Link";
import { Reveal } from "#src/components/Reveal";
import { Section } from "#src/components/Section";
import { AudienceBlock } from "#src/components/content/AudienceBlock";
import { Faq } from "#src/components/content/Faq";
import { PackCards } from "#src/components/content/PackCards";
import { ProcessSteps } from "#src/components/content/ProcessSteps";
import { ProductPhoto } from "#src/components/content/ProductPhoto";
import { HowItWorksStrip, byKind } from "#src/components/content/ProductStory";
import { TrustBlock } from "#src/components/content/TrustBlock";
import type { Data } from "./+data";

export default function Page() {
  const { t } = useTranslation();
  const { product, faq, reviews, settings } = useData<Data>();
  const mechanism = byKind(product.blocks, "mechanism");

  return (
    <>
      {/* hero: headline ≤ 2 lines on desktop, subtext ≤ 20 words, 1 primary + 1 secondary CTA */}
      <section className="bg-surface">
        <div className="container-page grid items-center gap-8 py-8 md:min-h-[calc(100dvh-4rem)] md:max-h-[820px] md:grid-cols-12 md:gap-10 md:py-16">
          <div className="md:col-span-7">
            <h1 className="display-1">{t("home.hero.headline")}</h1>
            <p className="lead mt-5 max-w-[46ch]">{t("home.hero.sub")}</p>
            <div className="mt-7 flex flex-col gap-3 sm:flex-row md:mt-9">
              <Link href="/test" className="btn-primary">{t("cta.test")}</Link>
              <Link href="/megafertil" className="btn-secondary">{t("cta.learnMore")}</Link>
            </div>
          </div>
          <div className="md:col-span-5">
            <div className="relative mx-auto max-w-md overflow-hidden rounded-[var(--radius-card)] bg-brand-50 md:max-w-none">
              <ProductPhoto
                name="megafertil-180-front"
                alt={t("home.hero.photoAlt")}
                sizes="(min-width: 768px) 42vw, 100vw"
                priority
                className="h-auto w-full object-cover"
                style={{ aspectRatio: "3 / 4", maxHeight: "68dvh", objectPosition: "center 40%" }}
              />
            </div>
          </div>
        </div>
      </section>

      <Section title={t("home.audience.title")}>
        <AudienceBlock />
      </Section>

      {mechanism.length > 0 && (
        <Section title={t("home.how.storyTitle")} tone="tinted">
          <Reveal>
            <div className="band">
              <HowItWorksStrip blocks={product.blocks} />
              <Link href="/megafertil#mechanism" className="btn-secondary mt-8">{t("cta.learnMore")}</Link>
            </div>
          </Reveal>
        </Section>
      )}

      <Section title={t("home.how.title")}>
        <ProcessSteps />
        <div className="mt-10 flex flex-col gap-3 sm:flex-row md:mt-12">
          <Link href="/test" className="btn-primary">{t("cta.test")}</Link>
          <Link href="/consultation" className="btn-secondary">{t("cta.consult")}</Link>
        </div>
      </Section>

      {product.variants.length > 0 && (
        <Section title={t("product.packs.title")} intro={t("home.packs.intro")} tone="tinted">
          <PackCards variants={product.variants} settings={settings} />
        </Section>
      )}

      <Section title={t("home.trust.title")}>
        <div className="grid gap-8 md:grid-cols-12 md:gap-12">
          <div className="md:col-span-7">
            <TrustBlock media={product.media} reviews={reviews} compact />
          </div>
          <figure className="md:col-span-5">
            <ProductPhoto
              name="megafertil-45-lifestyle"
              alt={t("product.photos.lifestyle45")}
              sizes="(min-width: 768px) 40vw, 100vw"
              className="h-auto w-full rounded-[var(--radius-card)] object-cover"
              style={{ aspectRatio: "4 / 3", objectPosition: "center 55%" }}
            />
          </figure>
        </div>
      </Section>

      {faq.length > 0 && (
        <Section title={t("home.faqTeaser.title")} tone="tinted">
          <div className="max-w-3xl">
            <Faq items={faq} emptyText={t("faq.empty")} />
            <Link href="/faq" className="btn-secondary mt-6">{t("home.faqTeaser.all")}</Link>
          </div>
        </Section>
      )}
    </>
  );
}
