import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { renderWithLocale } from "#src/test/render";
import { Footer } from "./Footer";

describe("Footer", () => {
  it("links every section in the page's language", () => {
    renderWithLocale(<Footer />, "ru", "/");
    const nav = screen.getByRole("navigation", { name: "Footer" });
    const hrefs = within(nav)
      .getAllByRole("link")
      .map((a) => a.getAttribute("href"));
    expect(hrefs).toEqual(["/ru/megafertil", "/ru/test", "/ru/consultation", "/ru/articles", "/ru/faq", "/ru/order"]);
  });

  // jsdom has no layout: this pins the classes; on a 390px phone the links were 21px tall
  // on a 35px pitch before each got a 40px row
  it("gives every footer link a 40px tap target", () => {
    renderWithLocale(<Footer phone="+998 71 200 00 00" telegram="https://t.me/example" />, "uz", "/");
    const links = screen.getAllByRole("link");
    expect(links).toHaveLength(8);
    for (const link of links) expect(link).toHaveClass("min-h-10", "items-center");
  });
});
