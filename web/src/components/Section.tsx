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
    <section id={id} className={(tone === "tinted" ? "bg-surface " : "") + "py-12 md:py-20 " + className}>
      <div className="container-page">
        {title && <h2 className="text-2xl font-bold tracking-tight md:text-4xl">{title}</h2>}
        {intro && <p className="mt-3 max-w-[65ch] text-base text-ink-soft md:text-lg">{intro}</p>}
        <div className={title ? "mt-8 md:mt-10" : ""}>{children}</div>
      </div>
    </section>
  );
}
