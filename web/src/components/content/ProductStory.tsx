// The product story (design iteration 2026-09-20): how it works, what each component
// does, folic acid vs Quatrefolic, men / women / couples, the course, safety. Every
// block is verbatim KB text approved in the admin; the Q-chips show the sources.
// Nothing here invents a claim: the copy is the data, the component only lays it out.
import { useTranslation } from "react-i18next";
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

export function SourceChips({ numbers }: { numbers: number[] }) {
  const { t } = useTranslation();
  if (numbers.length === 0) return null;
  return (
    <p className="mt-3 flex flex-wrap gap-1.5" aria-label={t("product.story.source")} data-testid="kb-chips">
      {numbers.map((n) => (
        <span key={n} className="rounded-md border border-line bg-canvas px-1.5 py-0.5 text-[11px] font-semibold text-muted">
          Q{n}
        </span>
      ))}
    </p>
  );
}

function BlockCard({ block, compact = false, hideTitle = false }: { block: ProductBlock; compact?: boolean; hideTitle?: boolean }) {
  return (
    <article className={compact ? "border-t border-line pt-4" : ""} data-testid={`block-${block.slug}`}>
      {!hideTitle && <h3 className={compact ? "text-base font-bold" : "text-xl font-bold"}>{block.title}</h3>}
      <SectionText text={block.text} className={compact ? "mt-1 text-base" : hideTitle ? "text-lg" : "mt-2 text-lg"} />
      <SourceChips numbers={block.source_kb} />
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
        <Section id="mechanism" title={t("product.story.mechanism")} tone="tinted">
          <div className="grid gap-8 md:grid-cols-2 md:gap-12">
            {mechanism.map((block) => (
              <BlockCard key={block.slug} block={block} />
            ))}
          </div>
        </Section>
      )}

      {components.length > 0 && (
        <Section id="components" title={t("product.story.components")} intro={t("product.story.componentsIntro")}>
          <div className="grid gap-x-10 gap-y-8 md:grid-cols-2">
            {featured.map((block) => (
              <BlockCard key={block.slug} block={block} />
            ))}
          </div>
          {rest.length > 0 && (
            <details className="group mt-8" data-testid="components-rest">
              <summary className="btn-secondary inline-flex cursor-pointer list-none [&::-webkit-details-marker]:hidden">
                <span className="group-open:hidden">{t("product.story.allComponents", { count: components.length })}</span>
                <span className="hidden group-open:inline">{t("product.story.fewerComponents")}</span>
              </summary>
              <div className="mt-6 grid gap-x-10 gap-y-5 md:grid-cols-2">
                {rest.map((block) => (
                  <BlockCard key={block.slug} block={block} compact />
                ))}
              </div>
            </details>
          )}
        </Section>
      )}

      {comparison.length > 0 && (
        <Section id="comparison" title={t("product.story.comparison")} tone="tinted">
          <div className="max-w-3xl">
            {comparison.map((block) => (
              <BlockCard key={block.slug} block={block} hideTitle={comparison.length === 1} />
            ))}
          </div>
        </Section>
      )}

      {audience.length > 0 && (
        <Section id="audience" title={t("product.story.audience")}>
          <div className={"grid gap-8 " + (audience.length > 2 ? "md:grid-cols-3" : "md:grid-cols-2")}>
            {audience.map((block) => (
              <BlockCard key={block.slug} block={block} />
            ))}
          </div>
        </Section>
      )}

      {(course.length > 0 || safety.length > 0) && (
        <Section id="course" title={t("product.story.course")} tone="tinted">
          <div className="grid gap-8 md:grid-cols-2 md:gap-12">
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
    <div className="grid gap-6 md:grid-cols-2 md:gap-10" data-testid="how-it-works-strip">
      {mechanism.map((block) => (
        <div key={block.slug}>
          <h3 className="text-lg font-bold">{block.title}</h3>
          <p className="mt-2 text-lg text-ink-soft">{firstParagraph(block.text)}</p>
          <SourceChips numbers={block.source_kb} />
        </div>
      ))}
    </div>
  );
}

export function firstParagraph(text: string): string {
  return text.split(/\n\s*\n/)[0]?.trim() ?? "";
}
