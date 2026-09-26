// The free test end to end on the compose stack (phone viewport): start, answer all
// questions, see a result, say Ha, leave a contact. Needs WEBSITE_TEST_PREVIEW=1 (or an
// approved definition) on the CRM. Leaves one TestSubmission + one Lead in the CRM
// with an obviously synthetic phone.
import { expect, test, type Page } from "@playwright/test";

const PHONE = process.env.E2E_TEST_PHONE ?? "+998900000001";

// Answers by option key (crm/website/test_definition.yaml). The "product" set lands on
// routing row 5 (RECOMMEND_PRODUCT, Q79 + Q9); the "specialist" set trips the under-18
// hard-stop so the page must not offer an order.
const PRODUCT_PATH: Record<string, string> = {
  planning: "both",
  age_female: "a30_34",
  age_male: "a25_34",
  months_trying: "m6_12",
  previous_pregnancies: "none",
  diagnoses: "none",
  serious_disease: "no",
  pregnant: "no",
  tests_done: "all",
  sperm_quality: "normal",
  amh: "normal",
  under_care: "no",
  ivf_planned: "no",
  stress: "low",
  sleep: "h6_7",
};
const SPECIALIST_PATH: Record<string, string> = { ...PRODUCT_PATH, age_female: "u18" };

async function answerAll(page: Page, answers: Record<string, string>) {
  await page.getByTestId("test-start").click();
  const question = page.getByTestId("test-question");
  await expect(question).toBeVisible();
  for (let i = 0; i < 15; i += 1) {
    const key = await question.getAttribute("data-question");
    const wanted = key ? answers[key] : undefined;
    const option = wanted ? question.locator(`[role="radio"][data-value="${wanted}"]`) : question.getByRole("radio").first();
    await option.click();
    await question.getByTestId("test-next").click();
  }
  const result = page.getByTestId("test-result");
  await expect(result).toBeVisible({ timeout: 15_000 });
  await expect(result.getByRole("heading", { level: 1 })).not.toBeEmpty();
  return result;
}

test.beforeEach(async ({ page }) => {
  await page.goto("/ru/test?utm_source=e2e&utm_medium=playwright&utm_campaign=smoke");
  await page.evaluate(() => window.localStorage.removeItem("mf.test"));
  await page.reload();
});

// CLAUDE.md rule 3: after a hard-stop the page (header and footer aside) links to neither
// the product page nor the order form. The product path proves the selector finds both.
const PRODUCT_LINKS = 'a[href$="/megafertil"], a[href*="/megafertil#"], a[href$="/order"]';

test("product path: result with the no-guarantee line, Ha, contact", async ({ page }) => {
  const result = await answerAll(page, PRODUCT_PATH);
  await expect(result.getByTestId("cta-order")).toBeVisible();
  await expect(result.getByTestId("cta-learn")).toBeVisible();
  await expect(page.locator("main").locator(PRODUCT_LINKS)).toHaveCount(2);
  await expect(result).toContainText("гарант"); // Q9, the KB's own no-guarantee line
  await page.screenshot({ path: "e2e-shots/test-result-product.png", fullPage: true });

  await result.getByTestId("contact-yes").click();
  const form = page.getByTestId("contact-form");
  await form.getByLabel("Ваше имя").fill("E2E Тест");
  await form.getByLabel("Ваш телефон").fill(PHONE);
  await form.getByRole("checkbox").check();
  await form.getByRole("button", { name: "Отправить" }).click();
  await expect(page.getByTestId("test-thanks")).toBeVisible();
  await expect(page.locator("main").locator(PRODUCT_LINKS)).toHaveCount(2);
  await page.screenshot({ path: "e2e-shots/test-thanks.png", fullPage: true });
});

test("hard-stop path: no product or order link, Yo'q is accepted", async ({ page }) => {
  const result = await answerAll(page, SPECIALIST_PATH);
  const main = page.locator("main");
  await expect(result.getByTestId("cta-order")).toHaveCount(0);
  await expect(main.locator(PRODUCT_LINKS)).toHaveCount(0);
  await result.getByTestId("contact-no").click();
  await expect(page.getByTestId("declined")).toBeVisible();
  await expect(main.locator(PRODUCT_LINKS)).toHaveCount(0);
  await page.screenshot({ path: "e2e-shots/test-result-specialist.png", fullPage: true });
});
