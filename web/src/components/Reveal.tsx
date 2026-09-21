import { m, useReducedMotion } from "motion/react";
import { createContext, useContext, useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { block, item, list } from "#src/motion/tokens";

type State = "static" | "hidden" | "shown";
type Tag = "div" | "ol" | "ul" | "dl" | "section";

interface RevealProps {
  children: ReactNode;
  /** Direct `RevealItem` children enter one after another (50 ms apart). */
  stagger?: boolean;
  as?: Tag;
  className?: string;
  testId?: string;
}

const StaggerContext = createContext(false);

/**
 * Fade-up on first view, server-safe: the HTML is rendered fully visible (crawlers,
 * no-JS, reduced motion), and only after mount is an element that is still below the
 * fold put into `hidden` (instantly) and animated to `shown` when it scrolls into view.
 * Reduced-motion users never leave `static`.
 */
export function Reveal({ children, stagger = false, as = "div", className = "", testId }: RevealProps) {
  const ref = useRef<HTMLElement | null>(null);
  const reduce = useReducedMotion();
  const [state, setState] = useState<State>("static");

  useEffect(() => {
    const el = ref.current;
    if (!el || reduce || typeof IntersectionObserver === "undefined") return;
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
  }, [reduce]);

  const Component = m[as];
  return (
    <StaggerContext.Provider value={stagger}>
      <Component ref={ref as never} className={className} data-testid={testId} data-reveal={state} initial={false} animate={state === "static" ? undefined : state} variants={stagger ? list : block}>
        {children}
      </Component>
    </StaggerContext.Provider>
  );
}

interface RevealItemProps {
  children: ReactNode;
  as?: "div" | "li" | "article";
  className?: string;
  testId?: string;
}

/** One entry of a staggered `Reveal`; outside one it is a plain element. */
export function RevealItem({ children, as = "div", className = "", testId }: RevealItemProps) {
  const staggered = useContext(StaggerContext);
  const Component = m[as];
  return (
    <Component className={className} data-testid={testId} variants={staggered ? item : undefined}>
      {children}
    </Component>
  );
}
