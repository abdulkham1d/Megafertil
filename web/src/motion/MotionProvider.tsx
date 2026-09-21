// Motion (motion/react) with lazy features: `m.*` components everywhere and the
// `domAnimation` set (animations, variants, exit; ~18 kB) fetched in its own chunk after
// hydration, so the LCP-critical bundle carries only Motion's core. Until the chunk
// arrives `m` elements render their initial styles; the hero copy therefore appears a
// beat after the headline on a cold, slow connection and immediately on a warm one.
// `reducedMotion="user"` is the single reduced-motion switch for the site: with the OS
// setting on, transforms are skipped and opacity animations complete instantly, which
// also keeps server-rendered `initial` styles from ever sticking after hydration.
import { LazyMotion, MotionConfig } from "motion/react";
import type { ReactNode } from "react";

const loadFeatures = () => import("./features").then((mod) => mod.default);

export function MotionProvider({ children }: { children: ReactNode }) {
  return (
    <LazyMotion features={loadFeatures} strict>
      <MotionConfig reducedMotion="user">{children}</MotionConfig>
    </LazyMotion>
  );
}
