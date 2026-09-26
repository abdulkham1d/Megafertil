import type { ReactNode } from "react";

interface SectionProps {
  id?: string;
  title?: string;
  intro?: string;
  /** Editorial running number ("01") set above the title. */
  index?: string;
  children: ReactNode;
  /** `ink` is the one full-bleed dark band per page. */
  tone?: "plain" | "ink";
  /** Vertical rhythm varies between sections on purpose: 48/72, 64/112, 96/160 px. */
  space?: "tight" | "base" | "loose";
  /** `split` puts the title in a left column and the content beside it on desktop. */
  layout?: "stack" | "split";
  className?: string;
}

const SPACE = {
  tight: "py-12 md:py-18",
  base: "py-16 md:py-28",
  loose: "py-24 md:py-40",
} as const;

/** A content section: one display headline, optional intro, no eyebrows, no cards around it. */
export function Section({ id, title, intro, index, children, tone = "plain", space = "base", layout = "stack", className = "" }: SectionProps) {
  const dark = tone === "ink";
  const head = title ? (
    <div className={layout === "split" ? "md:col-span-4" : ""}>
      {index && (
        <p aria-hidden="true" className={"mb-4 font-display text-base " + (dark ? "text-on-band-accent" : "text-accent")}>
          {index}
        </p>
      )}
      {/* between md and lg the split title column is only 208-290px wide: a long word at the
          fluid display size ran out of it (/ru at 844x390), so it takes the 32px step there */}
      <h2 className={"display-2 max-w-[20ch] " + (layout === "split" ? "md:max-lg:text-[2rem] " : "") + (dark ? "text-on-band" : "")}>{title}</h2>
      {intro && <p className={"mt-4 max-w-[52ch] text-base md:text-lg " + (dark ? "text-on-band-soft" : "text-ink-soft")}>{intro}</p>}
    </div>
  ) : null;

  return (
    <section id={id} className={(dark ? "bg-band text-on-band " : "") + SPACE[space] + " " + className}>
      <div className={"container-page " + (layout === "split" ? "md:grid md:grid-cols-12 md:gap-10" : "")}>
        {head}
        <div className={layout === "split" ? "mt-8 md:col-span-8 md:mt-0" : title ? "mt-10 md:mt-14" : ""}>{children}</div>
      </div>
    </section>
  );
}
