import { describe, expect, it } from "vitest";
import { extractLocale, localizedPath } from "./locale";

describe("locale routing", () => {
  it("uz is the unprefixed default, ru is prefixed", () => {
    expect(extractLocale("/")).toEqual({ locale: "uz", pathname: "/" });
    expect(extractLocale("/test")).toEqual({ locale: "uz", pathname: "/test" });
    expect(extractLocale("/ru")).toEqual({ locale: "ru", pathname: "/" });
    expect(extractLocale("/ru/")).toEqual({ locale: "ru", pathname: "/" });
    expect(extractLocale("/ru/articles/abc")).toEqual({ locale: "ru", pathname: "/articles/abc" });
    expect(extractLocale("/uz/test")).toEqual({ locale: "uz", pathname: "/uz/test" }); // no uz prefix
  });

  it("builds localized paths", () => {
    expect(localizedPath("/test", "uz")).toBe("/test");
    expect(localizedPath("/test", "ru")).toBe("/ru/test");
    expect(localizedPath("/", "ru")).toBe("/ru");
    expect(localizedPath("order", "ru")).toBe("/ru/order");
  });
});
