import { describe, expect, it } from "vitest";
import type { ProductVariant } from "#src/lib/api";
import { clampQuantity, emptyDraft, formatAmount, isComplete, needsAddress, total, validate, withField } from "./order";

const v180: ProductVariant = { id: 1, sku: "MF-180", title: "180", capsules: 180, price: 1250000, old_price: null };
const v45: ProductVariant = { id: 2, sku: "MF-45", title: "45", capsules: 45, price: null, old_price: null };

const valid = {
  ...emptyDraft,
  variantId: 1,
  name: "Dilnoza",
  phone: "+998 90 123 45 67",
  region: "tashkent_city",
  address: "Chilonzor 5",
  consent: true,
};

describe("order validation", () => {
  it("an empty draft fails on every required field", () => {
    const errors = validate(emptyDraft);
    expect(Object.keys(errors).sort()).toEqual(["address", "consent", "name", "phone", "region", "variantId"]);
    expect(errors.phone).toBe("form.invalidPhone");
  });

  it("a complete courier order passes", () => {
    expect(validate(valid)).toEqual({});
    expect(isComplete(valid)).toBe(true);
  });

  it("pickup does not need an address, post does", () => {
    expect(needsAddress("pickup")).toBe(false);
    expect(validate({ ...valid, delivery: "pickup", address: "" })).toEqual({});
    expect(validate({ ...valid, delivery: "post", address: "" })).toEqual({ address: "form.required" });
  });

  it("rejects unknown regions and foreign phones", () => {
    expect(validate({ ...valid, region: "moscow" }).region).toBe("form.required");
    expect(validate({ ...valid, phone: "+7 900 000 00 00" }).phone).toBe("form.invalidPhone");
  });

  it("withField returns a new draft and leaves the old one alone", () => {
    const next = withField(emptyDraft, "name", "A");
    expect(next.name).toBe("A");
    expect(emptyDraft.name).toBe("");
  });
});

describe("quantity and total", () => {
  it("clamps the quantity to 1..20", () => {
    expect(clampQuantity(0)).toBe(1);
    expect(clampQuantity(21)).toBe(20);
    expect(clampQuantity(2.6)).toBe(3);
    expect(clampQuantity(Number.NaN)).toBe(1);
  });

  it("multiplies the price, and is null without a public price", () => {
    expect(total(v180, 2)).toBe(2500000);
    expect(total(v45, 3)).toBeNull();
    expect(total(undefined, 1)).toBeNull();
  });

  it("groups thousands", () => {
    expect(formatAmount(1250000)).toBe("1 250 000");
    expect(formatAmount(999)).toBe("999");
  });
});
