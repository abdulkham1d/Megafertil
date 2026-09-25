// "Get a consultation" in Phase 3b-2a = a callback request handled by a manager
// (the AI consultant widget is 3b-2b). Used on /consultation and when the test is
// not available yet. The CRM records callback_requested with the lead (and links a test
// finished in the same visit), so the browser sends no funnel event of its own.
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { requestCallback } from "#src/lib/api";
import { CheckDraw } from "#src/motion/CheckDraw";
import { captureAttribution } from "#src/lib/attribution";
import type { Locale } from "#src/lib/locale";
import { ContactForm, type ContactValues } from "#src/features/test/ContactForm";

export function CallbackBlock({ locale, title }: { locale: Locale; title?: string }) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  async function submit(values: ContactValues) {
    setBusy(true);
    setError(null);
    try {
      await requestCallback({ ...captureAttribution(), ...values, lang: locale });
      setDone(true);
    } catch {
      setError(t("test.error"));
    } finally {
      setBusy(false);
    }
  }

  if (done) {
    return (
      <div className="card p-6 text-center" data-testid="callback-thanks">
        <CheckDraw />
        <p className="mt-4 text-lg font-semibold">{t("test.contact.thanks")}</p>
      </div>
    );
  }
  return <ContactForm title={title ?? t("consultation.formTitle")} submitLabel={t("cta.callback")} busy={busy} error={error} onSubmit={submit} />;
}
