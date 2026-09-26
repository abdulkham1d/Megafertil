// Home (TZ §3). Layout families never repeat: editorial hero (headline across, lead and
// photo below on an asymmetric grid, photo bleeding to the right edge) → the KB's numbers
// as a figure strip → labelled rows with the other pack photo → full-bleed ink band from
// the KB blocks → split section with the numbered process → featured pack → fact strip →
// split FAQ. Rhythm varies per section; sections carry an editorial running number.
import { m } from "motion/react";
import { useTranslation } from "react-i18next";
import { useData } from "vike-react/useData";
import { usePageContext } from "vike-react/usePageContext";
import { Link } from "#src/components/Link";
import { Reveal } from "#src/components/Reveal";
import { Section } from "#src/components/Section";
import { AudienceBlock } from "#src/components/content/AudienceBlock";
import { Faq } from "#src/components/content/Faq";
import { NumbersBand } from "#src/components/content/NumbersBand";
import { PackCards } from "#src/components/content/PackCards";
import { ProcessSteps } from "#src/components/content/ProcessSteps";
import { ProductPhoto } from "#src/components/content/ProductPhoto";
import { HowItWorksStrip, byKind } from "#src/components/content/ProductStory";
import { TrustBlock } from "#src/components/content/TrustBlock";
import { HeroPhoto } from "#src/motion/HeroPhoto";
import { heroInitial, heroItem, heroList } from "#src/motion/tokens";
import type { Data } from "./+data";

export default function Page() {
  const { t } = useTranslation();
  const { product, faq, reviews, settings } = useData<Data>();
  const { isHydration } = usePageContext();
  const mechanism = byKind(product.blocks, "mechanism");

  return (
    <>
      {/* hero: the headline is static (LCP); lead, actions and the fact line ship visible in the
          server HTML and follow the headline in a stagger only after a client-side navigation */}
      <section className="overflow-x-clip pt-10 pb-8 md:pt-16 md:pb-0">
        <div className="container-page">
          <h1 className="display-1 max-w-[22ch]">{t("home.hero.headline")}</h1>
          <div className="mt-8 grid gap-8 md:mt-12 md:grid-cols-12 md:gap-10">
            <m.div className="md:col-span-5 md:pb-12 lg:col-span-4" variants={heroList} initial={heroInitial(isHydration)} animate="shown">
              <m.p className="lead max-w-[40ch]" variants={heroItem}>
                {t("home.hero.sub")}
              </m.p>
              <m.div className="mt-8 flex flex-col items-start gap-5" variants={heroItem}>
                <Link href="/test" className="btn-primary">
                  {t("cta.test")}
                </Link>
                <Link href="/megafertil" className="link">
                  {t("cta.learnMore")}
                </Link>
              </m.div>
              <m.p className="mt-10 text-sm text-muted md:mt-14" variants={heroItem}>
                {t("home.hero.facts", { packs: product.variants.map((v) => v.title).join(", ") })}
              </m.p>
            </m.div>
            <figure className="md:col-span-7 md:-mr-[max(2rem,calc((100vw-1200px)/2+2rem))] lg:col-span-8">
              <HeroPhoto className="rounded-[var(--radius-photo)] md:rounded-r-none">
                <ProductPhoto
                  name="megafertil-180-lifestyle"
                  crop="4x3"
                  alt={t("home.hero.photoAlt")}
                  sizes="(min-width: 1024px) 66vw, (min-width: 768px) 58vw, 100vw"
                  priority
                  className="aspect-[4/3] h-auto w-full object-cover"
                />
              </HeroPhoto>
            </figure>
          </div>
        </div>
      </section>

      <NumbersBand />

      <Section title={t("home.audience.title")} index="01" space="base">
        <AudienceBlock />
      </Section>

      {mechanism.length > 0 && (
        <Section title={t("home.how.storyTitle")} index="02" tone="ink" layout="split" space="base">
          <Reveal>
            <HowItWorksStrip blocks={product.blocks} />
            <p className="mt-10">
              <Link href="/megafertil#mechanism" className="link !text-on-band-accent !decoration-on-band-accent/50 hover:!text-on-band">
                {t("home.how.more")}
              </Link>
            </p>
          </Reveal>
        </Section>
      )}

      <Section title={t("home.how.title")} intro={t("home.how.intro")} index="03" layout="split" space="loose">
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
        <Section title={t("product.packs.title")} intro={t("home.packs.intro")} index="04" space="tight">
          <Reveal>
            <PackCards variants={product.variants} settings={settings} />
          </Reveal>
        </Section>
      )}

      <section aria-label={t("trust.label")} className="py-6 md:py-10">
        <div className="container-page">
          <TrustBlock media={product.media} reviews={reviews} />
        </div>
      </section>

      {faq.length > 0 && (
        <Section title={t("home.faqTeaser.title")} index="05" layout="split" space="base">
          <Reveal>
            <Faq items={faq} emptyText={t("faq.empty")} />
            <p className="mt-8">
              <Link href="/faq" className="link">
                {t("home.faqTeaser.all")}
              </Link>
            </p>
          </Reveal>
        </Section>
      )}
    </>
  );
}
