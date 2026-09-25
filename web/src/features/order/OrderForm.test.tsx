import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ProductVariant, SiteSettings } from "#src/lib/api";
import { renderWithLocale } from "#src/test/render";
import { OrderForm } from "./OrderForm";

const api = vi.hoisted(() => ({ placeOrder: vi.fn() }));
vi.mock("#src/lib/api", async (importOriginal) => ({ ...(await importOriginal<typeof import("#src/lib/api")>()), ...api }));
const attribution = vi.hoisted(() => ({ track: vi.fn(), trackBeacon: vi.fn() }));
vi.mock("#src/lib/attribution", async (importOriginal) => ({ ...(await importOriginal<typeof import("#src/lib/attribution")>()), ...attribution }));

const variants: ProductVariant[] = [
  { id: 1, sku: "MF-180", title: "180 капсул", capsules: 180, price: 1250000, old_price: null },
  { id: 2, sku: "MF-45", title: "45 капсул", capsules: 45, price: null, old_price: null },
];
const settings: SiteSettings = { brand_name: "MegaFertil", phone: "", telegram: "", delivery_text: "", order_note: "", currency: "UZS" };

describe("OrderForm", () => {
  beforeEach(() => {
    api.placeOrder.mockReset().mockResolvedValue({ id: "o-1", amount: 2500000, currency: "UZS" });
    attribution.track.mockReset();
    attribution.trackBeacon.mockReset();
    window.sessionStorage.clear();
  });

  it("shows the total for the selected pack and quantity, or price on request", async () => {
    const user = userEvent.setup();
    renderWithLocale(<OrderForm variants={variants} settings={settings} locale="ru" />, "ru");
    expect(screen.getByTestId("order-total").textContent).toBe("1 250 000 UZS");
    await user.click(screen.getByRole("button", { name: "Больше" }));
    expect(screen.getByTestId("order-total").textContent).toBe("2 500 000 UZS");
    await user.click(screen.getByRole("radio", { name: /45 капсул/ }));
    expect(screen.getByTestId("order-total")).toHaveTextContent("Цену подтвердит менеджер");
  });

  it("blocks an incomplete order and explains each field", async () => {
    const user = userEvent.setup();
    renderWithLocale(<OrderForm variants={variants} settings={settings} locale="ru" />, "ru");
    await user.click(screen.getByTestId("order-submit"));
    expect(api.placeOrder).not.toHaveBeenCalled();
    expect(screen.getByLabelText("Ваше имя")).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByLabelText("Ваш телефон")).toHaveAccessibleDescription("Введите номер, начиная с +998");
    expect(screen.getByLabelText("Регион")).toHaveAttribute("aria-invalid", "true");
  });

  it("places a courier order with a normalised phone and shows the thank-you", async () => {
    const user = userEvent.setup();
    renderWithLocale(<OrderForm variants={variants} settings={settings} locale="uz" initialVariantId={2} />, "uz");
    await user.type(screen.getByLabelText("Ismingiz"), "Dilnoza");
    await user.type(screen.getByLabelText("Telefon raqamingiz"), "90 123 45 67");
    await user.selectOptions(screen.getByLabelText("Viloyat"), "samarkand");
    await user.type(screen.getByLabelText("Manzil"), "Registon 1");
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByTestId("order-submit"));
    await screen.findByTestId("order-thanks");
    expect(api.placeOrder).toHaveBeenCalledTimes(1);
    expect(api.placeOrder.mock.calls[0]?.[0]).toMatchObject({
      variant_id: 2,
      quantity: 1,
      name: "Dilnoza",
      phone: "+998901234567",
      region: "samarkand",
      address: "Registon 1",
      delivery_method: "courier",
      lang: "uz",
      website: "",
    });
    // checkout_started is the browser's; order_placed is recorded by the server with the lead
    expect(attribution.track).toHaveBeenCalledWith("checkout_started", "uz");
    expect(attribution.track.mock.calls.map((call) => call[0])).not.toContain("order_placed");
  });

  it("pickup needs no address", async () => {
    const user = userEvent.setup();
    renderWithLocale(<OrderForm variants={variants} settings={settings} locale="ru" />, "ru");
    await user.click(screen.getByRole("radio", { name: "Самовывоз" }));
    expect(screen.queryByLabelText("Адрес")).toBeNull();
  });
});
