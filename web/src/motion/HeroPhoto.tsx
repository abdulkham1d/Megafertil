// The hero photograph: settles from a 4 % zoom on load and drifts a few pixels against
// the scroll (parallax, ±20 px). Opacity never changes, so the image is painted at once
// and stays the LCP candidate. Reduced motion: no drift; the zoom is a transform and is
// dropped by MotionConfig.
import { m, useReducedMotion, useScroll, useTransform } from "motion/react";
import { useRef, type ReactNode } from "react";
import { EASE_OUT } from "#src/motion/tokens";

export function HeroPhoto({ children, className = "" }: { children: ReactNode; className?: string }) {
  const ref = useRef<HTMLDivElement | null>(null);
  const reduce = useReducedMotion();
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start end", "end start"] });
  const y = useTransform(scrollYProgress, [0, 1], reduce ? [0, 0] : [20, -20]);
  return (
    <div ref={ref} className={"overflow-hidden " + className}>
      <m.div style={{ y }} initial={{ scale: 1.04 }} animate={{ scale: 1 }} transition={{ duration: 1.1, ease: EASE_OUT }}>
        {children}
      </m.div>
    </div>
  );
}
