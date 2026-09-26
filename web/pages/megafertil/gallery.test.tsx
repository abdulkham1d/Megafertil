import { cleanup, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ProductMedia } from "#src/lib/api";
import { renderWithLocale } from "#src/test/render";
import type { Data } from "./+data";

const state = vi.hoisted(() => ({ data: null as unknown as Data }));
vi.mock("vike-react/useData", () => ({ useData: () => state.data }));
vi.mock("#src/lib/attribution", () => ({ track: vi.fn() }));

import Page from "./+Page";

const upload = (i: number): ProductMedia => ({ kind: "image", url: `/media/site/photo-${i}.jpg`, title: `Photo ${i}` });

function renderWith(uploads: number) {
  state.data = {
    product: { name: "MegaFertil Premium", sections: [], blocks: [], variants: [], media: Array.from({ length: uploads }, (_, i) => upload(i)) },
    faq: [],
    reviews: [],
    settings: { brand_name: "MegaFertil", phone: "", telegram: "", delivery_text: "", order_note: "", currency: "UZS" },
  };
  renderWithLocale(<Page />, "uz", "/megafertil");
  const gallery = screen.getByTestId("photo-gallery");
  return { gallery, photos: Array.from(gallery.querySelectorAll("img")) };
}

// jsdom has no layout: these pin the classes. The phone QA found the two client photos
// and one portrait upload in two columns, the upload alone and taller beside an empty cell.
describe("product page photo gallery", () => {
  beforeEach(() => vi.clearAllMocks());

  it("gives every photo, client crop or upload, the same 4:3 box", () => {
    const { photos } = renderWith(1);
    expect(photos).toHaveLength(3);
    for (const photo of photos) {
      expect(photo).toHaveClass("photo", "aspect-[4/3]", "w-full");
      expect(photo.getAttribute("style") ?? "").not.toMatch(/aspect-ratio/);
    }
  });

  it("three photos: one row of three from sm, on a phone the first one takes the row", () => {
    const { gallery, photos } = renderWith(1);
    expect(gallery).toHaveClass("grid-cols-2", "sm:grid-cols-3");
    expect(photos[0]).toHaveClass("col-span-2", "sm:col-span-1");
    for (const photo of photos.slice(1)) expect(photo.className).not.toMatch(/col-span/);
  });

  it("an even count stays in pairs with no photo spanning", () => {
    for (const uploads of [0, 2]) {
      const { gallery, photos } = renderWith(uploads);
      expect(gallery).toHaveClass("grid-cols-2");
      expect(gallery.className).not.toMatch(/grid-cols-3/);
      for (const photo of photos) expect(photo.className).not.toMatch(/col-span/);
      cleanup();
    }
  });

  it("an odd count not divisible by three keeps pairs and the first photo takes a whole row", () => {
    const { gallery, photos } = renderWith(3);
    expect(photos).toHaveLength(5);
    expect(gallery.className).not.toMatch(/grid-cols-3/);
    expect(photos[0]).toHaveClass("col-span-2");
    expect(photos[0]).not.toHaveClass("sm:col-span-1");
  });
});
