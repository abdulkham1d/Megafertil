// Order form on the compose stack (phone viewport): preselected pack from the URL,
// quantity, contact, region, address → Order in the CRM → thank-you.
import { expect, test } from "@playwright/test";

const PHONE = process.env.E2E_TEST_PHONE ?? "+998900000001";

test("order: pack from URL → form → thank-you", async ({ page }) => {
  await page.goto("/ru/order?variant=2&utm_source=e2e&utm_campaign=order");
  const form = page.getByTestId("order-form");
  await expect(form.locator('[role="radio"][data-value="2"]')).toHaveAttribute("aria-checked", "true");
  await form.getByRole("button", { name: "Больше" }).click();
  await form.getByLabel("Ваше имя").fill("E2E Заказ");
  await form.getByLabel("Ваш телефон").fill(PHONE);
  await form.getByLabel("Регион").selectOption("tashkent_city");
  await form.getByLabel("Район / город").fill("Юнусабад");
  await form.getByLabel("Адрес").fill("ул. Тестовая, 1");
  await form.getByRole("checkbox").check();
  await page.screenshot({ path: "e2e-shots/order-form.png", fullPage: true });
  await form.getByTestId("order-submit").click();
  await expect(page.getByTestId("order-thanks")).toBeVisible({ timeout: 15_000 });
  await page.screenshot({ path: "e2e-shots/order-thanks.png", fullPage: true });
});

test("pages render on a phone: home, product, faq", async ({ page }) => {
  for (const [path, name] of [
    ["/", "home"],
    ["/megafertil", "product"],
    ["/faq", "faq"],
    ["/ru/megafertil", "product-ru"],
  ] as const) {
    await page.goto(path);
    await expect(page.locator("h1")).toBeVisible();
    await page.screenshot({ path: `e2e-shots/${name}.png`, fullPage: true });
  }
  await page.goto("/ru/megafertil");
  await expect(page.getByTestId("packs")).toBeVisible();
  await expect(page.getByTestId("faq").locator("details")).toHaveCount(6);
  await expect(page.locator("#reviews")).toHaveCount(0); // nothing verified yet: no placeholder testimonials
});
