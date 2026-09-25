// Screen-width switches for markup that differs on a phone (cards instead of wide
// tables). CSS handles everything else; these match the breakpoints in responsive.css.
// Without matchMedia (jsdom, very old browsers) the desktop markup is rendered.
import { useCallback, useSyncExternalStore } from "react";

/** Below 640px: list pages show cards instead of tables. */
export const PHONE = "(max-width: 639.98px)";
/** Below 768px: the transcript is stacked turn cards. */
export const NARROW = "(max-width: 767.98px)";

function media(query: string): MediaQueryList | null {
  return typeof window !== "undefined" && typeof window.matchMedia === "function"
    ? window.matchMedia(query)
    : null;
}

function subscribe(query: string, onChange: () => void): () => void {
  const list = media(query);
  if (!list) return () => {};
  if (typeof list.addEventListener === "function") {
    list.addEventListener("change", onChange);
    return () => list.removeEventListener("change", onChange);
  }
  // Safari before 14
  list.addListener(onChange);
  return () => list.removeListener(onChange);
}

export function useMediaQuery(query: string): boolean {
  const onSubscribe = useCallback((onChange: () => void) => subscribe(query, onChange), [query]);
  return useSyncExternalStore(
    onSubscribe,
    () => media(query)?.matches ?? false,
    () => false,
  );
}
