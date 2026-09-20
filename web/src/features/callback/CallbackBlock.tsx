// "Get a consultation" in Phase 3b-2a = a callback request handled by a manager
// (the AI consultant widget is 3b-2b). Used on /consultation and when the test is
// not available yet.
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Check } from "@phosphor-icons/react";
import { requestCallback } from "#src/lib/api";
import { captureAttribution, track } from "#src/lib/attribution";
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
      track("callback_requested", locale);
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
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-ok-100 text-ok-600">
          <Check size={26} weight="bold" aria-hidden="true" />
        </div>
        <p className="mt-4 text-lg font-semibold">{t("test.contact.thanks")}</p>
      </div>
    );
  }
  return <ContactForm title={title ?? t("consultation.formTitle")} submitLabel={t("cta.callback")} busy={busy} error={error} onSubmit={submit} />;
}
