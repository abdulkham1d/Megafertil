// Home (TZ §3). Layout families never repeat: editorial hero (headline across, lead and
// photo below on an asymmetric grid, photo bleeding to the right edge) → labelled rows
// with the other pack photo → full-bleed ink band from the KB blocks → split section with
// the numbered process → featured pack → fact strip → split FAQ. Rhythm varies per section.
import type { CSSProperties } from "react";
import { useTranslation } from "react-i18next";
import { useData } from "vike-react/useData";
import { Link } from "#src/components/Link";
import { Section } from "#src/components/Section";
import { AudienceBlock } from "#src/components/content/AudienceBlock";
import { Faq } from "#src/components/content/Faq";
import { PackCards } from "#src/components/content/PackCards";
import { ProcessSteps } from "#src/components/content/ProcessSteps";
import { ProductPhoto } from "#src/components/content/ProductPhoto";
import { HowItWorksStrip, byKind } from "#src/components/content/ProductStory";
import { TrustBlock } from "#src/components/content/TrustBlock";
import type { Data } from "./+data";

const enter = (i: number): CSSProperties => ({ "--i": i }) as CSSProperties;

export default function Page() {
  const { t } = useTranslation();
  const { product, faq, reviews, settings } = useData<Data>();
  const mechanism = byKind(product.blocks, "mechanism");

  return (
    <>
      {/* hero: the headline is static (LCP); lead, actions and caption enter with a 50 ms stagger */}
      <section className="overflow-x-clip pt-10 pb-8 md:pt-16 md:pb-0">
        <div className="container-page">
          <h1 className="display-1 max-w-[22ch]">{t("home.hero.headline")}</h1>
          <div className="mt-8 grid gap-8 md:mt-12 md:grid-cols-12 md:gap-10">
            <div className="md:col-span-5 md:pb-12 lg:col-span-4">
              <p className="lead enter max-w-[40ch]" style={enter(1)}>
                {t("home.hero.sub")}
              </p>
              <div className="enter mt-8 flex flex-col items-start gap-5" style={enter(2)}>
                <Link href="/test" className="btn-primary">
                  {t("cta.test")}
                </Link>
                <Link href="/megafertil" className="link">
                  {t("cta.learnMore")}
                </Link>
              </div>
              <p className="enter mt-10 text-sm text-muted md:mt-14" style={enter(3)}>
                {t("home.hero.facts", {
                  packs: product.variants.map((v) => v.title).join(", "),
                })}
              </p>
            </div>
            <figure className="md:col-span-7 md:-mr-[max(2rem,calc((100vw-1200px)/2+2rem))] lg:col-span-8">
              <ProductPhoto
                name="megafertil-180-lifestyle"
                alt={t("home.hero.photoAlt")}
                sizes="(min-width: 1024px) 66vw, (min-width: 768px) 58vw, 100vw"
                priority
                className="photo h-auto w-full md:rounded-r-none"
                style={{ aspectRatio: "4 / 3", objectPosition: "center 45%" }}
              />
            </figure>
          </div>
        </div>
      </section>

      <Section title={t("home.audience.title")} space="base">
        <AudienceBlock />
      </Section>

      {mechanism.length > 0 && (
        <Section title={t("home.how.storyTitle")} tone="ink" layout="split" space="base">
          <HowItWorksStrip blocks={product.blocks} />
          <p className="mt-10">
            <Link href="/megafertil#mechanism" className="link !text-accent-on-ink !decoration-accent-on-ink/50 hover:!text-paper">
              {t("home.how.more")}
            </Link>
          </p>
        </Section>
      )}

      <Section title={t("home.how.title")} intro={t("home.how.intro")} layout="split" space="loose">
        <ProcessSteps />
        <div className="mt-10 flex flex-col gap-4 sm:flex-row sm:items-center sm:gap-6 md:mt-12">
          <Link href="/test" className="btn-primary">
            {t("cta.test")}
          </Link>
          <Link href="/consultation" className="link">
            {t("cta.consult")}
          </Link>
        </div>
      </Section>

      {product.variants.length > 0 && (
        <Section title={t("product.packs.title")} intro={t("home.packs.intro")} space="tight">
          <PackCards variants={product.variants} settings={settings} />
        </Section>
      )}

      <section aria-label={t("trust.label")} className="py-6 md:py-10">
        <div className="container-page">
          <TrustBlock media={product.media} reviews={reviews} />
        </div>
      </section>

      {faq.length > 0 && (
        <Section title={t("home.faqTeaser.title")} layout="split" space="base">
          <Faq items={faq} emptyText={t("faq.empty")} />
          <p className="mt-8">
            <Link href="/faq" className="link">
              {t("home.faqTeaser.all")}
            </Link>
          </p>
        </Section>
      )}
    </>
  );
}
