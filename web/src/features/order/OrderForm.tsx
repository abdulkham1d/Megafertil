// The order form (TZ §14): pack, quantity, name, phone, region / district / address,
// delivery method, comment → POST /api/public/orders → thank-you with the manager step.
// Funnel: checkout_started on the first interaction, checkout_abandoned on pagehide
// while unfinished, order_placed on success. Prices come from the API; a pack without
// a public price shows "price on request" and the order still goes through.
import { useEffect, useRef, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Check, Minus, Plus } from "@phosphor-icons/react";
import { Link } from "#src/components/Link";
import { RadioCards } from "#src/components/RadioCards";
import { ApiError, placeOrder, type OrderOut, type ProductVariant, type SiteSettings } from "#src/lib/api";
import { captureAttribution, track, trackBeacon } from "#src/lib/attribution";
import type { Locale } from "#src/lib/locale";
import { formatPhoneInput, normalizePhone } from "#src/lib/phone";
import { REGIONS } from "#src/lib/regions";
import {
  DELIVERY_METHODS,
  MAX_QUANTITY,
  MIN_QUANTITY,
  clampQuantity,
  emptyDraft,
  formatAmount,
  needsAddress,
  total,
  validate,
  withField,
  type OrderDraft,
  type OrderErrors,
} from "./order";

interface OrderFormProps {
  variants: ProductVariant[];
  settings: SiteSettings;
  locale: Locale;
  initialVariantId?: number | null;
}

export function OrderForm({ variants, settings, locale, initialVariantId = null }: OrderFormProps) {
  const { t } = useTranslation();
  const preselected = variants.find((v) => v.id === initialVariantId)?.id ?? variants[0]?.id ?? null;
  const [draft, setDraft] = useState<OrderDraft>({ ...emptyDraft, variantId: preselected });
  const [touched, setTouched] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [placed, setPlaced] = useState<OrderOut | null>(null);
  const started = useRef(false);
  const placedRef = useRef(false);

  const variant = variants.find((v) => v.id === draft.variantId);
  const errors: OrderErrors = touched ? validate(draft) : {};
  const sum = total(variant, draft.quantity);

  useEffect(() => {
    function onHide() {
      if (started.current && !placedRef.current) trackBeacon("checkout_abandoned", locale);
    }
    window.addEventListener("pagehide", onHide);
    return () => window.removeEventListener("pagehide", onHide);
  }, [locale]);

  function update<K extends keyof OrderDraft>(field: K, value: OrderDraft[K]) {
    if (!started.current) {
      started.current = true;
      track("checkout_started", locale);
    }
    setDraft((d) => withField(d, field, value));
    setError(null);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setTouched(true);
    if (Object.keys(validate(draft)).length > 0 || draft.variantId === null || busy) return;
    setBusy(true);
    try {
      const out = await placeOrder({
        ...captureAttribution(),
        variant_id: draft.variantId,
        quantity: clampQuantity(draft.quantity),
        name: draft.name.trim(),
        phone: normalizePhone(draft.phone),
        region: draft.region,
        district: draft.district.trim(),
        address: draft.address.trim(),
        delivery_method: draft.delivery,
        comment: draft.comment.trim(),
        lang: locale,
        website: draft.website,
      });
      placedRef.current = true;
      setPlaced(out);
      track("order_placed", locale);
      window.scrollTo({ top: 0 });
    } catch (e) {
      setError(e instanceof ApiError && e.status === 429 ? t("form.tooMany") : t("order.error"));
    } finally {
      setBusy(false);
    }
  }

  if (placed) {
    return (
      <div className="card p-6 text-center md:p-8" data-testid="order-thanks">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-ok-100 text-ok-600">
          <Check size={26} weight="bold" aria-hidden="true" />
        </div>
        <h2 className="mt-4 text-2xl font-bold">{t("order.thanksTitle")}</h2>
        <p className="mt-2 text-ink-soft">{t("order.thanks")}</p>
        {placed.amount !== null && (
          <p className="mt-4 text-lg font-semibold">
            {t("order.total")}: {formatAmount(placed.amount)} {placed.currency}
          </p>
        )}
        <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:justify-center">
          <Link href="/" className="btn-secondary">{t("order.backHome")}</Link>
          <Link href="/articles" className="btn-ghost">{t("nav.articles")}</Link>
        </div>
      </div>
    );
  }

  return (
    <form className="grid gap-8 md:grid-cols-12" onSubmit={submit} noValidate data-testid="order-form">
      <div className="grid content-start gap-6 md:col-span-7">
        {/* pack */}
        <div>
          <p id="order-variant-label" className="field-label">{t("order.variant")}</p>
          <RadioCards
            labelledBy="order-variant-label"
            columns={2}
            size="md"
            value={draft.variantId === null ? null : String(draft.variantId)}
            onChange={(key) => update("variantId", Number(key))}
            options={variants.map((v) => ({
              key: String(v.id),
              label: v.title,
              description: v.price === null ? t("product.packs.priceOnRequest") : `${formatAmount(v.price)} ${settings.currency}`,
            }))}
          />
          {errors.variantId && <FieldError id="order-variant-error">{t(errors.variantId)}</FieldError>}
        </div>

        {/* quantity */}
        <div>
          <label className="field-label" htmlFor="order-quantity">{t("order.quantity")}</label>
          <div className="flex items-center gap-2">
            <button
              type="button"
              className="btn-secondary !min-h-11 !px-3"
              aria-label={t("order.decrease")}
              disabled={draft.quantity <= MIN_QUANTITY}
              onClick={() => update("quantity", clampQuantity(draft.quantity - 1))}
            >
              <Minus size={18} aria-hidden="true" />
            </button>
            <input
              id="order-quantity"
              name="quantity"
              className="field-input w-20 text-center"
              type="number"
              inputMode="numeric"
              min={MIN_QUANTITY}
              max={MAX_QUANTITY}
              value={draft.quantity}
              onChange={(e) => update("quantity", clampQuantity(Number(e.target.value)))}
            />
            <button
              type="button"
              className="btn-secondary !min-h-11 !px-3"
              aria-label={t("order.increase")}
              disabled={draft.quantity >= MAX_QUANTITY}
              onClick={() => update("quantity", clampQuantity(draft.quantity + 1))}
            >
              <Plus size={18} aria-hidden="true" />
            </button>
          </div>
        </div>

        {/* contact */}
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="field-label" htmlFor="order-name">{t("order.name")}</label>
            <input
              id="order-name"
              name="name"
              className="field-input"
              autoComplete="name"
              value={draft.name}
              onChange={(e) => update("name", e.target.value)}
              aria-invalid={Boolean(errors.name)}
              aria-describedby={errors.name ? "order-name-error" : undefined}
            />
            {errors.name && <FieldError id="order-name-error">{t(errors.name)}</FieldError>}
          </div>
          <div>
            <label className="field-label" htmlFor="order-phone">{t("order.phone")}</label>
            <input
              id="order-phone"
              name="phone"
              className="field-input"
              type="tel"
              inputMode="tel"
              autoComplete="tel"
              placeholder={t("form.phonePlaceholder")}
              value={draft.phone}
              onChange={(e) => update("phone", formatPhoneInput(e.target.value))}
              aria-invalid={Boolean(errors.phone)}
              aria-describedby={errors.phone ? "order-phone-error" : undefined}
            />
            {errors.phone && <FieldError id="order-phone-error">{t(errors.phone)}</FieldError>}
          </div>
        </div>

        {/* delivery */}
        <fieldset>
          <legend className="field-label">{t("order.delivery")}</legend>
          <div className="grid gap-2 sm:grid-cols-3">
            {DELIVERY_METHODS.map((method) => (
              <label
                key={method}
                className={
                  "flex min-h-12 cursor-pointer items-center gap-3 rounded-[var(--radius-control)] border px-4 py-2 " +
                  (draft.delivery === method ? "border-brand-600 bg-brand-50" : "border-line-strong bg-surface")
                }
              >
                <input
                  type="radio"
                  name="delivery"
                  value={method}
                  checked={draft.delivery === method}
                  onChange={() => update("delivery", method)}
                  className="h-4 w-4"
                />
                <span className="font-medium">{t(`order.deliveryOptions.${method}`)}</span>
              </label>
            ))}
          </div>
          {settings.delivery_text && <p className="mt-2 text-sm text-muted">{settings.delivery_text}</p>}
        </fieldset>

        {/* where */}
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="field-label" htmlFor="order-region">{t("order.region")}</label>
            <select
              id="order-region"
              name="region"
              className="field-input"
              value={draft.region}
              onChange={(e) => update("region", e.target.value)}
              aria-invalid={Boolean(errors.region)}
              aria-describedby={errors.region ? "order-region-error" : undefined}
            >
              <option value="">{t("order.selectRegion")}</option>
              {REGIONS.map((r) => (
                <option key={r.code} value={r.code}>
                  {r[locale]}
                </option>
              ))}
            </select>
            {errors.region && <FieldError id="order-region-error">{t(errors.region)}</FieldError>}
          </div>
          <div>
            <label className="field-label" htmlFor="order-district">{t("order.district")}</label>
            <input
              id="order-district"
              name="district"
              className="field-input"
              autoComplete="address-level2"
              value={draft.district}
              onChange={(e) => update("district", e.target.value)}
            />
          </div>
        </div>
        {needsAddress(draft.delivery) && (
          <div>
            <label className="field-label" htmlFor="order-address">{t("order.address")}</label>
            <input
              id="order-address"
              name="address"
              className="field-input"
              autoComplete="street-address"
              value={draft.address}
              onChange={(e) => update("address", e.target.value)}
              aria-invalid={Boolean(errors.address)}
              aria-describedby={errors.address ? "order-address-error" : undefined}
            />
            {errors.address && <FieldError id="order-address-error">{t(errors.address)}</FieldError>}
          </div>
        )}
        <div>
          <label className="field-label" htmlFor="order-comment">{t("order.comment")}</label>
          <textarea
            id="order-comment"
            name="comment"
            className="field-input min-h-24"
            maxLength={1000}
            value={draft.comment}
            onChange={(e) => update("comment", e.target.value)}
          />
        </div>
        <div className="absolute -left-[9999px] top-auto h-px w-px overflow-hidden" aria-hidden="true">
          <label htmlFor="order-website">Website</label>
          <input id="order-website" name="website" tabIndex={-1} autoComplete="off" value={draft.website} onChange={(e) => update("website", e.target.value)} />
        </div>
      </div>

      {/* summary */}
      <aside className="md:col-span-5">
        <div className="card p-5 md:sticky md:top-24 md:p-6" data-testid="order-summary">
          <h2 className="text-lg font-bold">{t("order.heading")}</h2>
          <dl className="mt-4 grid gap-2 text-sm">
            <div className="flex justify-between gap-4">
              <dt className="text-muted">{t("order.variant")}</dt>
              <dd className="font-medium">{variant ? variant.title : "—"}</dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-muted">{t("order.quantity")}</dt>
              <dd className="font-medium">{draft.quantity}</dd>
            </div>
            <div className="flex justify-between gap-4 border-t border-line pt-3 text-base">
              <dt className="font-semibold">{t("order.total")}</dt>
              <dd className="font-bold" data-testid="order-total">
                {sum === null ? t("product.packs.priceOnRequest") : `${formatAmount(sum)} ${settings.currency}`}
              </dd>
            </div>
          </dl>
          <label className="mt-5 flex items-start gap-3 text-sm text-ink-soft">
            <input
              type="checkbox"
              className="mt-1 h-4 w-4"
              checked={draft.consent}
              onChange={(e) => update("consent", e.target.checked)}
              aria-invalid={Boolean(errors.consent)}
              aria-describedby={errors.consent ? "order-consent-error" : undefined}
            />
            <span>{t("order.consent")}</span>
          </label>
          {errors.consent && <FieldError id="order-consent-error">{t(errors.consent)}</FieldError>}
          {error && (
            <p className="field-error" role="alert">
              {error}
            </p>
          )}
          <button type="submit" className="btn-primary mt-5 w-full" disabled={busy} data-testid="order-submit">
            {busy ? t("form.sending") : t("order.submit")}
          </button>
          <p className="mt-3 text-center text-xs text-muted">{settings.order_note || t("order.note")}</p>
        </div>
      </aside>
    </form>
  );
}

function FieldError({ id, children }: { id: string; children: ReactNode }) {
  return (
    <p id={id} className="field-error" role="alert">
      {children}
    </p>
  );
}
