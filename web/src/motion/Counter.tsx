// A figure that counts up to its value the first time it scrolls into view. Renders the
// final value on the server and for reduced motion; the count runs on a MotionValue that
// `m.span` writes straight into the DOM, so no React re-render happens per frame. The
// tween is a 20-line rAF loop rather than Motion's `animate()`, which would add the
// standalone animation engine to the LCP-critical bundle.
import { m, useMotionValue, useReducedMotion, useTransform } from "motion/react";
import { useEffect, useRef, useState } from "react";

interface CounterProps {
  value: number;
  /** Text before / after the figure, kept static ("3–", " мкг"). */
  prefix?: string;
  suffix?: string;
  duration?: number;
  className?: string;
}

export function formatFigure(n: number): string {
  return new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 0, useGrouping: false }).format(Math.round(n));
}

/** ease-out quint, the same curve as EASE_OUT in tokens.ts */
export function easeOut(t: number): number {
  return 1 - Math.pow(1 - t, 5);
}

export function Counter({ value, prefix = "", suffix = "", duration = 1.2, className = "" }: CounterProps) {
  const ref = useRef<HTMLSpanElement | null>(null);
  const reduce = useReducedMotion();
  const [inView, setInView] = useState(false);
  const count = useMotionValue(value);
  const text = useTransform(count, formatFigure);

  useEffect(() => {
    const el = ref.current;
    if (!el || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setInView(true);
          observer.disconnect();
        }
      },
      { rootMargin: "0px 0px -10% 0px" },
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!inView || reduce) return;
    const start = performance.now();
    let frame = 0;
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / (duration * 1000));
      count.set(value * easeOut(t));
      if (t < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [inView, reduce, value, duration, count]);

  return (
    <span ref={ref} className={className} style={{ fontVariantNumeric: "tabular-nums" }}>
      {prefix}
      <m.span>{text}</m.span>
      {suffix}
    </span>
  );
}
