import { useEffect, useRef, useState } from "react";
import type { CSSProperties, ReactNode } from "react";

interface RevealProps {
  children: ReactNode;
  /** Stagger step in ms; the direct children carry `style={{ "--i": n }}` and get `n × stagger` delay. */
  stagger?: number;
  /** The wrapper element; `ol` when the staggered children are list items. */
  as?: "div" | "ol";
  className?: string;
  testId?: string;
}

/**
 * Fade-up on first view (350 ms, 16 px, ease-out). Server HTML is fully visible (no JS,
 * crawlers, reduced motion); on the client the element is hidden only if it is still below
 * the fold at mount and revealed by an IntersectionObserver through a CSS transition
 * (`.reveal` in styles.css). With `stagger`, each direct child transitions in turn.
 */
export function Reveal({ children, stagger, as: Tag = "div", className = "", testId }: RevealProps) {
  const ref = useRef<HTMLElement | null>(null);
  const [state, setState] = useState<"static" | "hidden" | "shown">("static");

  useEffect(() => {
    const el = ref.current;
    if (!el || typeof IntersectionObserver === "undefined") return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    if (el.getBoundingClientRect().top < window.innerHeight) return; // already in view: no flash
    setState("hidden");
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setState("shown");
          observer.disconnect();
        }
      },
      { rootMargin: "0px 0px -40px 0px" },
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  const motion = state === "static" ? "" : stagger ? "reveal-stagger" : "reveal";
  const shown = state === "shown" ? "reveal-shown" : "";
  const style = stagger ? ({ "--stagger": `${stagger}ms` } as CSSProperties) : undefined;
  return (
    <Tag ref={ref as never} className={`${className} ${motion} ${shown}`.trim()} style={style} data-reveal={state} data-testid={testId}>
      {children}
    </Tag>
  );
}
