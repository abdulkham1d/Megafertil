// Funnel bookkeeping for every page (TZ §9): a page_view per route, attribution captured
// from the landing URL, and whatever is still batched is beaconed when the page goes
// away. Renders nothing. No third-party analytics (CLAUDE.md rule 12).
import { useEffect } from "react";
import { captureAttribution, flushOnPageHide, track } from "#src/lib/attribution";
import type { Locale } from "#src/lib/locale";

interface PageTrackingProps {
  locale: Locale;
  pathname: string;
}

export function PageTracking({ locale, pathname }: PageTrackingProps) {
  useEffect(() => flushOnPageHide(), []);
  useEffect(() => {
    captureAttribution();
    track("page_view", locale, pathname);
  }, [locale, pathname]);
  return null;
}
