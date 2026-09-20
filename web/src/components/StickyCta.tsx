import { useTranslation } from "react-i18next";
import { Link } from "./Link";

/** Phone-only bottom bar: the TZ's three first-screen actions stay one tap away. */
export function StickyCta() {
  const { t } = useTranslation();
  return (
    <div className="fixed inset-x-0 bottom-0 z-20 border-t border-line bg-paper/95 p-3 backdrop-blur md:hidden" style={{ paddingBottom: "max(0.75rem, env(safe-area-inset-bottom))" }}>
      <div className="grid grid-cols-2 gap-2">
        <Link href="/test" className="btn-secondary !min-h-12 !px-3 !text-sm">{t("nav.test")}</Link>
        <Link href="/order" className="btn-primary !min-h-12 !px-3 !text-sm">{t("cta.order")}</Link>
      </div>
    </div>
  );
}
