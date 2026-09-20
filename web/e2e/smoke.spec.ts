// Phase 3b-2a acceptance on the compose stack, as CLAUDE.md §11 words it, on a phone
// viewport:
//   utm link → the 15-question test → Ha → name + phone → the Lead is in the CRM with
//   status test_done, answers, result and utm → an order → Order on the lead →
//   an article and a FAQ entry created in the admin appear on the site in uz and ru →
//   the private APIs are unreachable through the public origin → no token in the bundle.
// The CRM checks go through the session UI API as admin. Credentials from the
// environment (never in the repo): E2E_ADMIN_PASSWORD (DEMO_ADMIN_PASSWORD of infra/.env),
// E2E_ADMIN_USER (admin), E2E_CRM_URL (http://localhost:8010), E2E_BASE_URL (:8081).
// The admin-created article and FAQ entry are deleted at the end.
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

const ADMIN = process.env.E2E_ADMIN_USER ?? "admin";
const ADMIN_PASSWORD = process.env.E2E_ADMIN_PASSWORD;
const CRM = (process.env.E2E_CRM_URL ?? "http://localhost:8010").replace(/\/$/, "");
const STAMP = Date.now().toString(36);
const PHONE = `+99890${String(Date.now() % 10_000_000).padStart(7, "0")}`; // unique per run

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

test.skip(!ADMIN_PASSWORD, "set E2E_ADMIN_PASSWORD (DEMO_ADMIN_PASSWORD of infra/.env)");
test.describe.configure({ mode: "serial" });

// ---- CRM helpers (session UI API + Django admin forms) ----------------------------

async function crmLogin(api: APIRequestContext) {
  await api.get(`${CRM}/api/ui/auth/me`); // sets csrftoken
  const csrf = (await api.storageState()).cookies.find((c) => c.name === "csrftoken")?.value ?? "";
  const res = await api.post(`${CRM}/api/ui/auth/login`, {
    headers: { "X-CSRFToken": csrf, Referer: `${CRM}/` },
    data: { username: ADMIN, password: ADMIN_PASSWORD },
  });
  expect(res.status(), await res.text()).toBe(200);
  return csrf;
}

async function adminPost(api: APIRequestContext, path: string, form: Record<string, string>) {
  const page = await api.get(`${CRM}${path}`);
  expect(page.status()).toBe(200);
  const token = /name="csrfmiddlewaretoken" value="([^"]+)"/.exec(await page.text())?.[1] ?? "";
  const res = await api.post(`${CRM}${path}`, {
    headers: { Referer: `${CRM}${path}` },
    form: { csrfmiddlewaretoken: token, ...form },
    maxRedirects: 0,
  });
  expect([200, 302], `POST ${path}: ${res.status()}`).toContain(res.status());
  return res;
}

async function adminIdFromChangelist(api: APIRequestContext, model: string, query: string): Promise<string> {
  const res = await api.get(`${CRM}/admin/website/${model}/?q=${encodeURIComponent(query)}`);
  const match = new RegExp(`/admin/website/${model}/(\\d+)/change/`).exec(await res.text());
  expect(match, `${model} "${query}" not found in the admin changelist`).not.toBeNull();
  return match![1]!;
}

// ---- 1. utm → test → Ha → contact → Lead ------------------------------------------

async function runTest(page: Page) {
  await page.goto(`/ru/test?utm_source=smoke&utm_medium=e2e&utm_campaign=${STAMP}`);
  await page.evaluate(() => window.localStorage.removeItem("mf.test"));
  await page.reload();
  await page.getByTestId("test-start").click();
  const question = page.getByTestId("test-question");
  for (let i = 0; i < 15; i += 1) {
    const key = await question.getAttribute("data-question");
    await question.locator(`[role="radio"][data-value="${PRODUCT_PATH[key ?? ""] ?? ""}"]`).click();
    await question.getByTestId("test-next").click();
  }
  const result = page.getByTestId("test-result");
  await expect(result).toBeVisible({ timeout: 15_000 });
  await expect(result.getByTestId("cta-order")).toBeVisible();
  await result.getByTestId("contact-yes").click();
  const form = page.getByTestId("contact-form");
  await form.getByLabel("Ваше имя").fill(`Smoke ${STAMP}`);
  await form.getByLabel("Ваш телефон").fill(PHONE);
  await form.getByRole("checkbox").check();
  await form.getByRole("button", { name: "Отправить" }).click();
  await expect(page.getByTestId("test-thanks")).toBeVisible();
}

test("test → Ha → contact lands a Lead with test_done, answers, result and utm", async ({ page, playwright }) => {
  await runTest(page);
  const api = await playwright.request.newContext();
  await crmLogin(api);
  const list = await (await api.get(`${CRM}/api/ui/leads?phone=${encodeURIComponent(PHONE)}`)).json();
  expect(list.total).toBe(1);
  const lead = await (await api.get(`${CRM}/api/ui/leads/${list.items[0].id}`)).json();
  expect(lead).toMatchObject({
    name: `Smoke ${STAMP}`,
    status: "test_done",
    utm_source: "smoke",
    utm_medium: "e2e",
    utm_campaign: STAMP,
    landing_path: "/ru/test",
    language: "ru",
  });
  expect(lead.submissions).toHaveLength(1);
  expect(lead.submissions[0]).toMatchObject({ verdict: "RECOMMEND_PRODUCT", result_key: "product", wants_contact: true });
  expect(Object.keys(lead.submissions[0].answers)).toHaveLength(15);
  expect(lead.submissions[0].kb_numbers).toContain(79);
  await api.dispose();
});

// ---- 2. order → Order on the same lead ----------------------------------------------

test("order form creates an Order on the lead and moves it to order_placed", async ({ page, playwright }) => {
  await page.goto("/ru/order");
  const form = page.getByTestId("order-form");
  await form.locator('[role="radio"]').first().click();
  await form.getByLabel("Ваше имя").fill(`Smoke ${STAMP}`);
  await form.getByLabel("Ваш телефон").fill(PHONE);
  await form.getByLabel("Регион").selectOption("samarkand");
  await form.getByLabel("Адрес").fill("Smoke street 1");
  await form.getByRole("checkbox").check();
  await form.getByTestId("order-submit").click();
  await expect(page.getByTestId("order-thanks")).toBeVisible({ timeout: 15_000 });

  const api = await playwright.request.newContext();
  await crmLogin(api);
  const list = await (await api.get(`${CRM}/api/ui/leads?phone=${encodeURIComponent(PHONE)}`)).json();
  expect(list.total).toBe(1); // still one lead per person
  const lead = await (await api.get(`${CRM}/api/ui/leads/${list.items[0].id}`)).json();
  expect(lead.status).toBe("order_placed");
  expect(lead.orders).toHaveLength(1);
  expect(lead.orders[0]).toMatchObject({ status: "new", delivery_method: "courier", region: "samarkand", quantity: 1 });
  await api.dispose();
});

// ---- 3. admin content appears on the site in both languages -------------------------

test("an article and a FAQ entry added in the admin appear in uz and ru", async ({ page, playwright }) => {
  const api = await playwright.request.newContext();
  await crmLogin(api);
  const slug = `smoke-${STAMP}`;
  const now = new Date();
  await adminPost(api, "/admin/website/article/add/", {
    slug,
    category: "preparation",
    author: "Smoke",
    published_at_0: now.toISOString().slice(0, 10),
    published_at_1: "00:00:00",
    title_uz: `Smoke maqola ${STAMP}`,
    lead_uz: "Tekshiruv.",
    body_uz: "<p>Matn.</p>",
    published_uz: "on",
    title_ru: `Smoke статья ${STAMP}`,
    lead_ru: "Проверка.",
    body_ru: "<p>Текст.</p>",
    published_ru: "on",
    _save: "Save",
  });
  await adminPost(api, "/admin/website/faq/add/", {
    question_uz: `Smoke savol ${STAMP}?`,
    answer_uz: "Smoke javob.",
    question_ru: `Smoke вопрос ${STAMP}?`,
    answer_ru: "Smoke ответ.",
    order: "999",
    published_uz: "on",
    published_ru: "on",
    _save: "Save",
  });

  try {
    // the site caches CRM reads for 30 s: poll instead of asserting once
    for (const [path, text] of [
      [`/articles/${slug}`, `Smoke maqola ${STAMP}`],
      [`/ru/articles/${slug}`, `Smoke статья ${STAMP}`],
      ["/faq", `Smoke savol ${STAMP}?`],
      ["/ru/faq", `Smoke вопрос ${STAMP}?`],
    ] as const) {
      await expect
        .poll(async () => (await (await page.request.get(path)).text()).includes(text), { timeout: 45_000, intervals: [2000] })
        .toBe(true);
    }
    await page.goto(`/ru/articles/${slug}`);
    await expect(page.locator("h1")).toHaveText(`Smoke статья ${STAMP}`);
    await expect(page.getByTestId("article-body")).toContainText("Текст.");
  } finally {
    const articleId = await adminIdFromChangelist(api, "article", slug);
    await adminPost(api, `/admin/website/article/${articleId}/delete/`, { post: "yes" });
    const faqId = await adminIdFromChangelist(api, "faq", `Smoke savol ${STAMP}`);
    await adminPost(api, `/admin/website/faq/${faqId}/delete/`, { post: "yes" });
    await api.dispose();
  }
});

// ---- 4. private APIs and secrets never reach the public origin ----------------------

test("private APIs are 404 on the site and the bundle carries no token", async ({ page, request }) => {
  for (const path of ["/api/ui/auth/me", "/api/calls", "/api/leads", "/api/kb", "/admin/"]) {
    expect((await request.get(path)).status(), path).toBe(404);
  }
  await page.goto("/");
  const scripts = await page.locator("script[src]").evaluateAll((els) => els.map((el) => (el as HTMLScriptElement).src));
  expect(scripts.length).toBeGreaterThan(0);
  for (const src of scripts) {
    const body = await (await request.get(src)).text();
    expect(body, src).not.toMatch(/Authorization|Bearer |Token [0-9a-f]{20,}|SERVICE_TOKEN|DJANGO_SECRET/i);
  }
});
