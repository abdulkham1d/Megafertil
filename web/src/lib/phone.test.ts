import { describe, expect, it } from "vitest";
import { formatPhoneInput, isValidUzPhone, normalizePhone } from "./phone";

describe("phone helpers", () => {
  it("normalises Uzbek numbers the way the CRM does", () => {
    expect(normalizePhone("+998 90 123-45-67")).toBe("+998901234567");
    expect(normalizePhone("998901234567")).toBe("+998901234567");
    expect(normalizePhone("901234567")).toBe("+998901234567");
    expect(isValidUzPhone("90 123 45 67")).toBe(true);
    expect(isValidUzPhone("+7 900 123 45 67")).toBe(false);
    expect(isValidUzPhone("12345")).toBe(false);
  });

  it("formats while typing", () => {
    expect(formatPhoneInput("+99890")).toBe("+998 90");
    expect(formatPhoneInput("+998901234567")).toBe("+998 90 123 45 67");
  });
});
