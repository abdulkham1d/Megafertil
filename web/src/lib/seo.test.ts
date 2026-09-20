import { describe, expect, it } from "vitest";
import type { Article, ProductVariant } from "./api";
import { formatDate } from "./format";
import { articleLd, breadcrumbLd, faqLd, productLd } from "./seo";

const variants: ProductVariant[] = [
  { id: 1, sku: "MF-180", title: "180", capsules: 180, price: 1250000, old_price: null },
  { id: 2, sku: "MF-45", title: "45", capsules: 45, price: null, old_price: null },
];

describe("structured data", () => {
  it("Product carries offers only for packs with a public price", () => {
    const ld = productLd("Mega Fertile Premium", "d", variants, "UZS", "ru") as { offers?: { price: number; url: string }[] };
    expect(ld.offers).toHaveLength(1);
    expect(ld.offers?.[0]).toMatchObject({ price: 1250000, url: expect.stringContaining("/ru/order?variant=1") });
    expect(productLd("x", "d", [variants[1]!], "UZS", "uz")).not.toHaveProperty("offers");
  });

  it("FAQPage, Article and BreadcrumbList use localised absolute URLs", () => {
    expect((faqLd([{ id: 1, question: "Q", answer: "A" }]) as { mainEntity: unknown[] }).mainEntity).toHaveLength(1);
    const article: Article = {
      slug: "s",
      title: "T",
      lead: "L",
      category: "expert",
      cover: "",
      published_at: "2026-09-20T10:00:00Z",
      body_html: "",
      author: "",
      meta_description: "",
    };
    const ld = articleLd(article, "uz", "Perfect Pharma") as { mainEntityOfPage: string; description: string };
    expect(ld.mainEntityOfPage).toMatch(/\/articles\/s$/);
    expect(ld.description).toBe("L");
    expect(ld).not.toHaveProperty("author");
    const crumbs = breadcrumbLd([{ name: "A", path: "/" }, { name: "B", path: "/articles" }], "ru") as { itemListElement: { item: string }[] };
    expect(crumbs.itemListElement[1]?.item).toMatch(/\/ru\/articles$/);
  });
});

describe("formatDate", () => {
  it("is deterministic per language and tolerant of bad input", () => {
    expect(formatDate("2026-09-20T10:00:00Z", "uz")).toBe("20 sentabr 2026");
    expect(formatDate("2026-01-05T00:00:00Z", "ru")).toBe("5 января 2026");
    expect(formatDate("nope", "ru")).toBe("");
  });
});
