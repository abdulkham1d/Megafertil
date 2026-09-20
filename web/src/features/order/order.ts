// Pure order-form logic (TZ §14): the draft, validation and the total. No React, no
// network — TestWizard has the same split (wizard.ts) so both stay unit-testable.
import type { ProductVariant } from "#src/lib/api";
import { isValidUzPhone } from "#src/lib/phone";
import { REGIONS } from "#src/lib/regions";

export type DeliveryMethod = "courier" | "pickup" | "post";

export const DELIVERY_METHODS: readonly DeliveryMethod[] = ["courier", "pickup", "post"];
export const MIN_QUANTITY = 1;
export const MAX_QUANTITY = 20; // mirrors OrderPayload.quantity (le=20)

export interface OrderDraft {
  variantId: number | null;
  quantity: number;
  name: string;
  phone: string;
  region: string;
  district: string;
  address: string;
  delivery: DeliveryMethod;
  comment: string;
  consent: boolean;
  website: string; // honeypot, stays empty
}

export type OrderField = keyof OrderDraft;
export type OrderErrorKey = "form.required" | "form.invalidPhone";
export type OrderErrors = Partial<Record<OrderField, OrderErrorKey>>;

export const emptyDraft: OrderDraft = {
  variantId: null,
  quantity: 1,
  name: "",
  phone: "",
  region: "",
  district: "",
  address: "",
  delivery: "courier",
  comment: "",
  consent: false,
  website: "",
};

export function withField<K extends OrderField>(draft: OrderDraft, field: K, value: OrderDraft[K]): OrderDraft {
  return { ...draft, [field]: value };
}

export function clampQuantity(value: number): number {
  if (!Number.isFinite(value)) return MIN_QUANTITY;
  return Math.min(MAX_QUANTITY, Math.max(MIN_QUANTITY, Math.round(value)));
}

/** Pickup needs no address; courier and post do. District is optional everywhere. */
export function needsAddress(delivery: DeliveryMethod): boolean {
  return delivery !== "pickup";
}

export function validate(draft: OrderDraft): OrderErrors {
  const errors: OrderErrors = {};
  if (draft.variantId === null) errors.variantId = "form.required";
  if (draft.name.trim() === "") errors.name = "form.required";
  if (!isValidUzPhone(draft.phone)) errors.phone = "form.invalidPhone";
  if (!REGIONS.some((r) => r.code === draft.region)) errors.region = "form.required";
  if (needsAddress(draft.delivery) && draft.address.trim() === "") errors.address = "form.required";
  if (!draft.consent) errors.consent = "form.required";
  return errors;
}

export function isComplete(draft: OrderDraft): boolean {
  return Object.keys(validate(draft)).length === 0;
}

/** Total in the shop currency, or null when the variant has no public price yet. */
export function total(variant: ProductVariant | undefined, quantity: number): number | null {
  if (!variant || variant.price === null) return null;
  return variant.price * clampQuantity(quantity);
}

/** "1 250 000" — thousands grouped with a narrow no-break space; the currency is appended by the caller. */
export function formatAmount(amount: number): string {
  return Math.round(amount)
    .toString()
    .replace(/\B(?=(\d{3})+(?!\d))/g, " ");
}
