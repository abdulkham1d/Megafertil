// Name + phone form used after the test (Ha) and on the consultation page. Validates
// the Uzbek phone the same way the CRM does; the hidden "website" field is the honeypot.
import { useState } from "react";
import type { FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { formatPhoneInput, isValidUzPhone, normalizePhone } from "#src/lib/phone";

export interface ContactValues {
  name: string;
  phone: string;
  website: string;
}

interface ContactFormProps {
  title?: string;
  submitLabel?: string;
  busy: boolean;
  error?: string | null;
  onSubmit: (values: ContactValues) => void;
}

export function ContactForm({ title, submitLabel, busy, error, onSubmit }: ContactFormProps) {
  const { t } = useTranslation();
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [consent, setConsent] = useState(false);
  const [website, setWebsite] = useState("");
  const [touched, setTouched] = useState(false);

  const phoneOk = isValidUzPhone(phone);
  const nameOk = name.trim().length > 0;
  const canSubmit = phoneOk && nameOk && consent && !busy;

  function submit(event: FormEvent) {
    event.preventDefault();
    setTouched(true);
    if (!canSubmit) return;
    onSubmit({ name: name.trim(), phone: normalizePhone(phone), website });
  }

  return (
    <form className="card p-5 md:p-6" onSubmit={submit} noValidate data-testid="contact-form">
      {title && <h2 className="mb-4 text-xl font-semibold">{title}</h2>}
      <label className="field-label" htmlFor="contact-name">{t("test.contact.name")}</label>
      <input
        id="contact-name"
        name="name"
        className="field-input"
        autoComplete="name"
        value={name}
        onChange={(e) => setName(e.target.value)}
        aria-invalid={touched && !nameOk}
        aria-describedby={touched && !nameOk ? "contact-name-error" : undefined}
      />
      {touched && !nameOk && (
        <p id="contact-name-error" className="field-error" role="alert">
          {t("form.required")}
        </p>
      )}
      <label className="field-label mt-4" htmlFor="contact-phone">{t("test.contact.phone")}</label>
      <input
        id="contact-phone"
        name="phone"
        className="field-input"
        type="tel"
        inputMode="tel"
        autoComplete="tel"
        placeholder={t("form.phonePlaceholder")}
        value={phone}
        onChange={(e) => setPhone(formatPhoneInput(e.target.value))}
        aria-invalid={touched && !phoneOk}
        aria-describedby={touched && !phoneOk ? "contact-phone-error" : undefined}
      />
      {touched && !phoneOk && (
        <p id="contact-phone-error" className="field-error" role="alert">
          {t("form.invalidPhone")}
        </p>
      )}
      <div className="absolute -left-[9999px] top-auto h-px w-px overflow-hidden" aria-hidden="true">
        <label htmlFor="contact-website">Website</label>
        <input id="contact-website" name="website" tabIndex={-1} autoComplete="off" value={website} onChange={(e) => setWebsite(e.target.value)} />
      </div>
      <label className="mt-4 flex items-start gap-3 text-sm text-ink-soft">
        <input
          type="checkbox"
          className="mt-1 h-4 w-4"
          checked={consent}
          onChange={(e) => setConsent(e.target.checked)}
          aria-invalid={touched && !consent}
          aria-describedby={touched && !consent ? "contact-consent-error" : undefined}
        />
        <span>{t("test.contact.consent")}</span>
      </label>
      {touched && !consent && (
        <p id="contact-consent-error" className="field-error" role="alert">
          {t("form.required")}
        </p>
      )}
      {error && (
        <p className="field-error" role="alert">
          {error}
        </p>
      )}
      <button type="submit" className="btn-primary mt-5 w-full" disabled={busy}>
        {busy ? t("form.sending") : (submitLabel ?? t("test.contact.submit"))}
      </button>
    </form>
  );
}
