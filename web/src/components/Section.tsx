import type { ReactNode } from "react";

interface SectionProps {
  id?: string;
  title?: string;
  intro?: string;
  children: ReactNode;
  tone?: "plain" | "tinted";
  className?: string;
}

/** Vertical rhythm for content sections; one headline, optional intro, no eyebrows. */
export function Section({ id, title, intro, children, tone = "plain", className = "" }: SectionProps) {
  return (
    <section id={id} className={(tone === "tinted" ? "bg-surface " : "") + "py-14 md:py-24 " + className}>
      <div className="container-page">
        {title && <h2 className="display-2 max-w-[32ch]">{title}</h2>}
        {intro && <p className="mt-3 max-w-[60ch] text-base text-ink-soft md:text-lg">{intro}</p>}
        <div className={title ? "mt-8 md:mt-12" : ""}>{children}</div>
      </div>
    </section>
  );
}
