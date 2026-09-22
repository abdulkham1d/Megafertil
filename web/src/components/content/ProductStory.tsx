// The product story (design iteration 2026-09-20): how it works, what each component
// does, folic acid vs Quatrefolic, men / women / couples, the course, safety. Every
// block is verbatim KB text approved in the admin; the Q-chips show the sources.
// Nothing here invents a claim: the copy is the data, the component only lays it out.
import { useTranslation } from "react-i18next";
import { Reveal, RevealItem } from "#src/components/Reveal";
import { Section } from "#src/components/Section";
import { SectionText } from "#src/components/content/SectionText";
import type { BlockKind, ProductBlock } from "#src/lib/api";

const FEATURED_COMPONENTS = 4;

interface ProductStoryProps {
  blocks: ProductBlock[];
}

export function byKind(blocks: ProductBlock[], kind: BlockKind): ProductBlock[] {
  return blocks.filter((b) => b.kind === kind);
}

export function SourceChips({ numbers, onInk = false }: { numbers: number[]; onInk?: boolean }) {
  const { t } = useTranslation();
  if (numbers.length === 0) return null;
  return (
    <p className="mt-3 flex flex-wrap gap-1.5" aria-label={t("product.story.source")} data-testid="kb-chips">
      {numbers.map((n) => (
        <span key={n} className={"chip " + (onInk ? "border-on-band-soft/40 text-on-band-soft" : "")}>
          Q{n}
        </span>
      ))}
    </p>
  );
}

function BlockCard({ block, compact = false, hideTitle = false, onInk = false }: { block: ProductBlock; compact?: boolean; hideTitle?: boolean; onInk?: boolean }) {
  const title = compact ? "text-base font-semibold" : "text-xl font-semibold";
  return (
    <article className={compact ? "rule pt-4" : ""} data-testid={`block-${block.slug}`}>
      {!hideTitle && <h3 className={title + (onInk ? " text-on-band" : "")}>{block.title}</h3>}
      <SectionText text={block.text} className={(compact ? "mt-1 text-base" : hideTitle ? "text-lg" : "mt-2 text-lg") + (onInk ? " !text-on-band-soft" : "")} />
      <SourceChips numbers={block.source_kb} onInk={onInk} />
    </article>
  );
}

export function ProductStory({ blocks }: ProductStoryProps) {
  const { t } = useTranslation();
  const mechanism = byKind(blocks, "mechanism");
  const components = byKind(blocks, "component");
  const comparison = byKind(blocks, "comparison");
  const audience = byKind(blocks, "audience");
  const course = byKind(blocks, "course");
  const safety = byKind(blocks, "safety");
  if (blocks.length === 0) return null;
  const featured = components.slice(0, FEATURED_COMPONENTS);
  const rest = components.slice(FEATURED_COMPONENTS);

  return (
    <>
      {mechanism.length > 0 && (
        <Section id="mechanism" title={t("product.story.mechanism")} tone="ink" layout="split">
          <Reveal stagger className="grid gap-10 md:gap-12">
            {mechanism.map((block) => (
              <RevealItem key={block.slug}>
                <BlockCard block={block} onInk />
              </RevealItem>
            ))}
          </Reveal>
        </Section>
      )}

      {components.length > 0 && (
        <Section id="components" title={t("product.story.components")} intro={t("product.story.componentsIntro")} space="loose">
          <Reveal stagger className="grid gap-x-12 gap-y-10 md:grid-cols-2">
            {featured.map((block) => (
              <RevealItem key={block.slug}>
                <BlockCard block={block} />
              </RevealItem>
            ))}
          </Reveal>
          {rest.length > 0 && (
            <details className="group mt-10" data-testid="components-rest">
              <summary className="btn-secondary inline-flex cursor-pointer list-none [&::-webkit-details-marker]:hidden">
                <span className="group-open:hidden">
                  {t("product.story.allComponents", {
                    count: components.length,
                  })}
                </span>
                <span className="hidden group-open:inline">{t("product.story.fewerComponents")}</span>
              </summary>
              <div className="mt-8 grid gap-x-12 gap-y-6 md:grid-cols-2">
                {rest.map((block) => (
                  <BlockCard key={block.slug} block={block} compact />
                ))}
              </div>
            </details>
          )}
        </Section>
      )}

      {comparison.length > 0 && (
        <Section id="comparison" title={t("product.story.comparison")} layout="split" space="tight">
          <div className="max-w-[62ch]">
            {comparison.map((block) => (
              <BlockCard key={block.slug} block={block} hideTitle={comparison.length === 1} />
            ))}
          </div>
        </Section>
      )}

      {audience.length > 0 && (
        <Section id="audience" title={t("product.story.audience")}>
          <Reveal stagger className={"grid gap-10 md:gap-12 " + (audience.length > 2 ? "md:grid-cols-3" : "md:grid-cols-2")}>
            {audience.map((block) => (
              <RevealItem key={block.slug}>
                <BlockCard block={block} />
              </RevealItem>
            ))}
          </Reveal>
        </Section>
      )}

      {(course.length > 0 || safety.length > 0) && (
        <Section id="course" title={t("product.story.course")} layout="split" space="tight">
          <div className="grid gap-10">
            {[...course, ...safety].map((block) => (
              <BlockCard key={block.slug} block={block} />
            ))}
          </div>
        </Section>
      )}
    </>
  );
}

/** Home page strip: the "how it works" blocks in short, linking to the full story. */
export function HowItWorksStrip({ blocks }: ProductStoryProps) {
  const mechanism = byKind(blocks, "mechanism");
  if (mechanism.length === 0) return null;
  return (
    <div className="grid gap-8 md:grid-cols-2 md:gap-12" data-testid="how-it-works-strip">
      {mechanism.map((block) => (
        <div key={block.slug}>
          <h3 className="text-xl font-semibold text-on-band">{block.title}</h3>
          <p className="mt-2 max-w-[44ch] text-lg text-on-band-soft">{firstParagraph(block.text)}</p>
          <SourceChips numbers={block.source_kb} onInk />
        </div>
      ))}
    </div>
  );
}

export function firstParagraph(text: string): string {
  return text.split(/\n\s*\n/)[0]?.trim() ?? "";
}
