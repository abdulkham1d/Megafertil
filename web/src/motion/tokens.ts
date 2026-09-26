// One motion vocabulary for the site (docs/DECISIONS.md 2026-09-21, "Motion adopted"):
// enter with ease-out over 250–400 ms, exit faster with ease-in, springs only where
// something physical moves (the sticky bar, hover lifts), lists staggered 50 ms apart.
// Reduced motion is handled once, in MotionProvider (`reducedMotion="user"`): transforms
// are dropped and opacity changes become instant, so components never branch on it for
// server-rendered markup.
import type { Transition, Variants } from "motion/react";

export const EASE_OUT = [0.22, 1, 0.36, 1] as const;
export const EASE_IN = [0.64, 0, 0.78, 0] as const;

export const STAGGER = 0.05;

export const enter: Transition = { duration: 0.35, ease: EASE_OUT };
export const enterSlow: Transition = { duration: 0.9, ease: EASE_OUT };
export const exit: Transition = { duration: 0.18, ease: EASE_IN };
export const spring: Transition = { type: "spring", stiffness: 260, damping: 26 };

/** A block that fades up once. `hidden` is instant so a late "hide" never flashes. */
export const block: Variants = {
  hidden: { opacity: 0, y: 16, transition: { duration: 0 } },
  shown: { opacity: 1, y: 0, transition: enter },
};

/** A list whose items enter one after another; items use `item`. */
export const list: Variants = {
  hidden: { transition: { duration: 0 } },
  shown: { transition: { staggerChildren: STAGGER } },
};

export const item: Variants = {
  hidden: { opacity: 0, y: 14, transition: { duration: 0 } },
  shown: { opacity: 1, y: 0, transition: enter },
};

/**
 * Hero copy (lead, CTA row, facts) after a client-side navigation: the headline stays
 * static (LCP), the rest follows it. Never on the first paint: see `heroInitial`.
 */
export const heroList: Variants = {
  hidden: {},
  shown: { transition: { staggerChildren: 0.07, delayChildren: 0.05 } },
};

export const heroItem: Variants = {
  hidden: { opacity: 0, y: 12 },
  shown: { opacity: 1, y: 0, transition: enter },
};

/**
 * `initial` for the hero stagger, from Vike's `pageContext.isHydration` (undefined on
 * the server, true for the hydrating render, false after a client-side navigation). The
 * server HTML and its hydration carry the final state, so the lead and the CTAs are
 * visible without JS or before the lazy motion chunk (plan step HERO-SSR); the stagger
 * plays only when the page is entered from inside the site.
 */
export function heroInitial(isHydration: boolean | undefined): "hidden" | false {
  return isHydration === false ? "hidden" : false;
}
