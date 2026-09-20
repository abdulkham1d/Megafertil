import { useTranslation } from "react-i18next";
import { useData } from "vike-react/useData";
import { Link } from "#src/components/Link";
import { Section } from "#src/components/Section";
import { Reveal } from "#src/components/Reveal";
import { Faq } from "#src/components/content/Faq";
import { PackCards } from "#src/components/content/PackCards";
import { TrustBlock } from "#src/components/content/TrustBlock";
import { ProductPhoto } from "#src/components/content/ProductPhoto";
import { HowItWorksStrip, byKind } from "#src/components/content/ProductStory";
import { ChatCircleText, ClipboardText, Package, UserCircle } from "@phosphor-icons/react";
import type { Data } from "./+data";

export default function Page() {
  const { t } = useTranslation();
  const { product, faq, reviews, settings } = useData<Data>();
  const steps = t("home.how.steps", { returnObjects: true }) as { title: string; text: string }[];
  const stepIcons = [ClipboardText, UserCircle, ChatCircleText, Package];
  return (
    <>
      <section className="bg-surface">
        <div className="container-page grid items-center gap-6 py-8 md:min-h-[calc(100dvh-4rem)] md:grid-cols-12 md:gap-8 md:py-16">
          <div className="md:col-span-6">
            <h1 className="text-[2rem] font-extrabold leading-[1.05] tracking-tight md:text-5xl lg:text-6xl">{t("home.hero.headline")}</h1>
            <p className="mt-4 max-w-[60ch] text-base text-ink-soft md:mt-5 md:text-xl">{t("home.hero.sub")}</p>
            <div className="mt-6 flex flex-col gap-3 sm:flex-row md:mt-8">
              <Link href="/test" className="btn-primary">{t("cta.test")}</Link>
              <Link href="/megafertil" className="btn-secondary">{t("cta.learnMore")}</Link>
            </div>
          </div>
          <div className="md:col-span-6">
            <div className="relative mx-auto max-w-md overflow-hidden rounded-[var(--radius-card)] bg-brand-50 md:max-w-none">
              <ProductPhoto
                name="megafertil-180-front"
                alt={t("home.hero.photoAlt")}
                sizes="(min-width: 768px) 50vw, 100vw"
                priority
                className="h-auto w-full object-cover"
                style={{ aspectRatio: "3 / 4", maxHeight: "70dvh", objectPosition: "center 40%" }}
              />
            </div>
          </div>
        </div>
      </section>

      <Section title={t("home.audience.title")}>
        <div className="grid gap-4 md:grid-cols-3">
          {(["men", "women", "couples"] as const).map((key, i) => (
            <Reveal key={key} delay={i * 0.06}>
              <div className={"card h-full p-6 " + (i === 2 ? "bg-brand-800 text-white" : "")}>
                <h3 className={"text-xl font-bold " + (i === 2 ? "text-white" : "")}>{t(`home.audience.${key}.title`)}</h3>
                <p className={"mt-2 " + (i === 2 ? "text-brand-100" : "text-ink-soft")}>{t(`home.audience.${key}.text`)}</p>
              </div>
            </Reveal>
          ))}
        </div>
      </Section>

      <Section title={t("home.how.title")} tone="tinted">
        <ol className="grid gap-6 md:grid-cols-4">
          {steps.map((step, i) => {
            const Icon = stepIcons[i] ?? ClipboardText;
            return (
              <li key={step.title} className="flex gap-4 md:block">
                <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-brand-100 text-brand-700 md:mb-4">
                  <Icon size={22} weight="duotone" aria-hidden="true" />
                </div>
                <div>
                  <p className="text-sm font-semibold text-muted">{i + 1}</p>
                  <h3 className="text-lg font-bold">{step.title}</h3>
                  <p className="mt-1 text-ink-soft">{step.text}</p>
                </div>
              </li>
            );
          })}
        </ol>
        <div className="mt-10 flex flex-col gap-3 sm:flex-row">
          <Link href="/test" className="btn-primary">{t("cta.test")}</Link>
          <Link href="/consultation" className="btn-secondary">{t("cta.consult")}</Link>
        </div>
      </Section>

      {byKind(product.blocks, "mechanism").length > 0 && (
        <Section title={t("home.how.storyTitle")}>
          <HowItWorksStrip blocks={product.blocks} />
          <Link href="/megafertil#mechanism" className="btn-ghost mt-6">{t("cta.learnMore")}</Link>
        </Section>
      )}

      {product.variants.length > 0 && (
        <Section title={t("product.packs.title")} intro={t("home.packs.intro")}>
          <PackCards variants={product.variants} settings={settings} />
        </Section>
      )}

      <Section title={t("home.trust.title")} tone="tinted">
        <div className="grid gap-6 md:grid-cols-12">
          <figure className="md:col-span-5">
            <ProductPhoto
              name="megafertil-45-lifestyle"
              alt={t("product.photos.lifestyle45")}
              sizes="(min-width: 768px) 40vw, 100vw"
              className="h-auto w-full rounded-[var(--radius-card)] object-cover"
              style={{ aspectRatio: "4 / 3", objectPosition: "center 55%" }}
            />
          </figure>
          <div className="md:col-span-7">
            <TrustBlock media={product.media} reviews={reviews} compact />
            <Link href="/megafertil" className="btn-ghost mt-4">{t("cta.learnMore")}</Link>
          </div>
        </div>
      </Section>

      {faq.length > 0 && (
        <Section title={t("home.faqTeaser.title")}>
          <div className="max-w-3xl">
            <Faq items={faq} emptyText={t("faq.empty")} />
            <Link href="/faq" className="btn-secondary mt-6">{t("home.faqTeaser.all")}</Link>
          </div>
        </Section>
      )}
    </>
  );
}
