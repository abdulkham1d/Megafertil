// The motion layer's contracts: server markup is fully visible (the heroes included), the
// accordion is a real disclosure, figures format without grouping, the page wrapper never
// hides the first render.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderToString } from "react-dom/server";
import { I18nextProvider } from "react-i18next";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Reveal, RevealItem } from "#src/components/Reveal";
import { Faq } from "#src/components/content/Faq";
import { NumbersBand } from "#src/components/content/NumbersBand";
import { getI18n } from "#src/i18n";
import type { FaqItem } from "#src/lib/api";
import type { Locale } from "#src/lib/locale";
import { Counter, formatFigure } from "#src/motion/Counter";
import { MotionProvider } from "#src/motion/MotionProvider";
import { PageEnter } from "#src/motion/PageEnter";
import { heroInitial } from "#src/motion/tokens";
import { pageContextMock, renderWithLocale } from "#src/test/render";
import type { Data } from "../../pages/index/+data";

const pageData = vi.hoisted(() => ({ current: null as unknown as Data }));
vi.mock("vike-react/useData", () => ({ useData: () => pageData.current }));
vi.mock("#src/lib/attribution", () => ({ track: vi.fn() }));

import HomePage from "../../pages/index/+Page";
import ProductPage from "../../pages/megafertil/+Page";

const ssr = (ui: React.ReactElement) => renderToString(<MotionProvider>{ui}</MotionProvider>);

describe("Reveal", () => {
  it("renders visible HTML on the server, staggered or not", () => {
    const html = ssr(
      <Reveal stagger as="ul">
        <RevealItem as="li">one</RevealItem>
        <RevealItem as="li">two</RevealItem>
      </Reveal>,
    );
    expect(html).toContain("<ul");
    expect(html).toContain('data-reveal="static"');
    expect(html).not.toMatch(/opacity:\s*0/);
    expect(html).not.toContain("transform");
  });

  it("stays static in the DOM when the element is already in view", () => {
    renderWithLocale(
      <Reveal testId="block">
        <p>text</p>
      </Reveal>,
    );
    expect(screen.getByTestId("block")).toHaveAttribute("data-reveal", "static");
    expect(screen.getByText("text")).toBeVisible();
  });
});

describe("Faq", () => {
  const items: FaqItem[] = [
    { id: 1, question: "Q1?", answer: "A1." },
    { id: 2, question: "Q2?", answer: "A2." },
  ];

  it("is a disclosure: buttons with aria-expanded, one open answer at a time, keyboard toggling", async () => {
    const user = userEvent.setup();
    renderWithLocale(<Faq items={items} emptyText="none" />, "ru");
    const first = screen.getByRole("button", { name: "Q1?" });
    expect(first).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("region")).not.toBeInTheDocument();

    await user.click(first);
    expect(first).toHaveAttribute("aria-expanded", "true");
    const region = screen.getByRole("region");
    expect(region).toHaveAttribute("aria-labelledby", first.id);
    expect(within(region).getByText("A1.")).toBeInTheDocument();

    const second = screen.getByRole("button", { name: "Q2?" });
    second.focus();
    await user.keyboard("{Enter}");
    expect(second).toHaveAttribute("aria-expanded", "true");
    expect(first).toHaveAttribute("aria-expanded", "false");
    expect(screen.getAllByTestId("faq-item")).toHaveLength(2);
  });

  it("renders the answers hidden on the server (closed by default)", () => {
    const html = ssr(<Faq items={items} emptyText="none" />);
    expect(html).toContain('aria-expanded="false"');
    expect(html).not.toContain("A1.");
  });
});

describe("Counter and NumbersBand", () => {
  it("formats figures without grouping and renders the final value on the server", () => {
    expect(formatFigure(400)).toBe("400");
    expect(formatFigure(6.4)).toBe("6");
    const html = ssr(<Counter value={400} suffix=" мкг" />);
    expect(html).toContain("400");
    expect(html).toContain(" мкг");
  });

  it("lists the four KB figures with their source line", () => {
    renderWithLocale(<NumbersBand />, "ru");
    const band = screen.getByTestId("numbers");
    expect(within(band).getAllByRole("listitem")).toHaveLength(4);
    expect(band).toHaveTextContent("3–6");
    expect(band).toHaveTextContent("400 мкг");
    expect(band.parentElement).not.toHaveTextContent(/Q\d/); // no KB numbers on the site
  });
});

describe("PageEnter", () => {
  it("does not hide the first render", () => {
    const html = ssr(
      <PageEnter pathname="/">
        <p>page</p>
      </PageEnter>,
    );
    expect(html).toContain("page");
    expect(html).not.toMatch(/opacity:\s*0/);
  });
});

// Plan step HERO-SSR: the hero lead, the CTA row and the product facts ship visible in the
// server HTML (no JS, slow JS, crawlers); the stagger is kept for client-side navigation.
describe("hero server HTML", () => {
  const data: Data = {
    product: {
      name: "MegaFertil Premium",
      sections: [],
      blocks: [],
      variants: [{ id: 1, sku: "MF-180", title: "180", capsules: 180, price: null, old_price: null }],
      media: [],
    },
    faq: [],
    reviews: [],
    settings: { brand_name: "MegaFertil", phone: "", telegram: "", delivery_text: "", order_note: "", currency: "UZS" },
  };
  const LOCALES: Locale[] = ["uz", "ru"];
  const HIDDEN = /opacity:\s*0(?![.\d])/;

  afterEach(() => {
    delete (pageContextMock as { isHydration?: boolean }).isHydration;
  });

  function serverHero(Page: () => React.ReactElement, locale: Locale, pathname: string) {
    pageData.current = data;
    pageContextMock.locale = locale;
    pageContextMock.urlPathname = pathname;
    const html = renderToString(
      <I18nextProvider i18n={getI18n(locale)}>
        <MotionProvider>
          <Page />
        </MotionProvider>
      </I18nextProvider>,
    );
    const box = document.createElement("div");
    box.innerHTML = html;
    const hero = box.querySelector("section");
    if (!hero) throw new Error("no hero section in the server HTML");
    const hidden = [hero, ...hero.querySelectorAll("*")].filter((el) => HIDDEN.test(el.getAttribute("style") ?? ""));
    return { hero, hidden: hidden.map((el) => el.outerHTML.slice(0, 80)) };
  }

  it("only a client-side navigation starts the hero copy hidden", () => {
    expect(heroInitial(undefined)).toBe(false); // server render
    expect(heroInitial(true)).toBe(false); // hydration of the server HTML
    expect(heroInitial(false)).toBe("hidden");
  });

  for (const locale of LOCALES) {
    const t = getI18n(locale).t;
    const prefix = locale === "ru" ? "/ru" : "";

    it(`home (${locale}): lead, test CTA and fact line carry no opacity:0`, () => {
      const { hero, hidden } = serverHero(HomePage, locale, `${prefix}/`);
      expect(hero.querySelector(".lead")?.textContent).toBe(t("home.hero.sub"));
      expect(hero.querySelector("a.btn-primary")).toHaveAttribute("href", `${prefix}/test`);
      expect(hero.textContent).toContain(t("home.hero.facts", { packs: "180" }));
      expect(hidden).toEqual([]);
    });

    it(`product (${locale}): tagline, order CTA and facts carry no opacity:0`, () => {
      const { hero, hidden } = serverHero(ProductPage, locale, `${prefix}/megafertil`);
      expect(hero.querySelector(".lead")?.textContent).toBe(t("brand.tagline"));
      expect(hero.querySelector("a.btn-primary")).toHaveAttribute("href", `${prefix}/order`);
      const facts = hero.querySelector("dl");
      expect(facts?.textContent).toContain(t("brand.maker"));
      expect(facts?.textContent).toContain("180");
      expect(hidden).toEqual([]);
    });
  }

  it("a client-side navigation still staggers the hero in", () => {
    Object.assign(pageContextMock, { isHydration: false });
    expect(serverHero(HomePage, "ru", "/ru").hidden).not.toEqual([]);
    expect(serverHero(ProductPage, "ru", "/ru/megafertil").hidden).not.toEqual([]);
  });
});
