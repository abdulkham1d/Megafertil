import { AnimatePresence, m } from "motion/react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { spring } from "#src/motion/tokens";
import { Link } from "./Link";

/**
 * Phone-only bottom bar: the TZ's first-screen actions stay one tap away. It slides in
 * once the reader has scrolled past the hero (60 % of the viewport), so the first screen
 * is the headline and the photo, not a bar.
 */
export function StickyCta() {
  const { t } = useTranslation();
  const [shown, setShown] = useState(false);
  useEffect(() => {
    const update = () => setShown(window.scrollY > window.innerHeight * 0.6);
    update();
    window.addEventListener("scroll", update, { passive: true });
    return () => window.removeEventListener("scroll", update);
  }, []);

  return (
    <AnimatePresence>
      {shown && (
        <m.div
          key="sticky-cta"
          className="fixed inset-x-0 bottom-0 z-20 border-t border-line bg-paper/95 p-3 backdrop-blur md:hidden"
          style={{ paddingBottom: "max(0.75rem, env(safe-area-inset-bottom))" }}
          initial={{ y: "100%" }}
          animate={{ y: 0 }}
          exit={{ y: "100%", transition: { duration: 0.18 } }}
          transition={spring}
          data-testid="sticky-cta"
        >
          <div className="grid grid-cols-2 gap-2">
            <Link href="/test" className="btn-secondary !min-h-12 !px-3 !text-sm">
              {t("nav.test")}
            </Link>
            <Link href="/order" className="btn-primary !min-h-12 !px-3 !text-sm">
              {t("cta.order")}
            </Link>
          </div>
        </m.div>
      )}
    </AnimatePresence>
  );
}
