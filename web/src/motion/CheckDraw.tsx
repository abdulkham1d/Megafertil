// The success mark: a check that draws itself (pathLength 0 → 1) inside a soft circle.
// Used by the three "thank you" states. Decorative; the text next to it carries meaning.
import { m } from "motion/react";
import { EASE_OUT } from "#src/motion/tokens";

export function CheckDraw({ size = 56 }: { size?: number }) {
  return (
    <m.svg
      width={size}
      height={size}
      viewBox="0 0 56 56"
      aria-hidden="true"
      className="mx-auto block"
      initial={{ scale: 0.8, opacity: 0 }}
      animate={{ scale: 1, opacity: 1 }}
      transition={{ duration: 0.3, ease: EASE_OUT }}
    >
      <circle cx="28" cy="28" r="27" fill="var(--color-ok-tint)" />
      <m.path
        d="M17 29l7.5 7.5L40 21"
        fill="none"
        stroke="var(--color-ok)"
        strokeWidth="3"
        strokeLinecap="round"
        strokeLinejoin="round"
        initial={{ pathLength: 0 }}
        animate={{ pathLength: 1 }}
        transition={{ duration: 0.5, ease: EASE_OUT, delay: 0.15 }}
      />
    </m.svg>
  );
}
