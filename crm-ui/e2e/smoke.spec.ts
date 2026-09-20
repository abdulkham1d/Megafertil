// End-to-end smoke on the compose stack (CLAUDE.md Phase 3b-1 "done"):
//   consultant logs in, opens an entry, saves an Uzbek draft;
//   admin logs in, approves it, the status changes in the list;
//   a call page plays its recording and a KB number leads to the entry page.
// The entry's Uzbek text is restored at the end so the real KB is left as found (the
// audit events stay). Credentials come from the environment:
//   E2E_CONSULTANT_PASSWORD, E2E_ADMIN_PASSWORD (the DEMO_* values of infra/.env)
//   E2E_ENTRY (default 3), E2E_CALL (default 6), E2E_BASE_URL (default :8080)
import { expect, test } from "@playwright/test";
import type { APIRequestContext, Page } from "@playwright/test";

const CONSULTANT = process.env.E2E_CONSULTANT_USER ?? "consultant";
const ADMIN = process.env.E2E_ADMIN_USER ?? "admin";
const CONSULTANT_PASSWORD = process.env.E2E_CONSULTANT_PASSWORD;
const ADMIN_PASSWORD = process.env.E2E_ADMIN_PASSWORD;
const ENTRY = Number(process.env.E2E_ENTRY ?? "3");
const CALL = Number(process.env.E2E_CALL ?? "6");

const stamp = new Date().toISOString();
const DRAFT = {
  question_uz: `E2E savol ${stamp}`,
  answer_uz: `E2E javob ${stamp}`,
};

test.skip(
  !CONSULTANT_PASSWORD || !ADMIN_PASSWORD,
  "set E2E_CONSULTANT_PASSWORD and E2E_ADMIN_PASSWORD (infra/.env DEMO_* values)",
);

async function login(page: Page, username: string, password: string) {
  await page.goto("/login");
  await page.getByLabel("Логин").fill(username);
  await page.getByLabel("Пароль").fill(password);
  await page.getByRole("button", { name: "Войти" }).click();
  await expect(page.getByTestId("current-user")).toContainText(username);
}

async function logout(page: Page) {
  await page.getByRole("button", { name: "Выйти" }).click();
  await expect(page).toHaveURL(/\/login$/);
}

/** The CRM container migrates and warms the embedding model at start: give it a minute. */
async function waitForCrm(request: APIRequestContext) {
  const deadline = Date.now() + 90_000;
  for (;;) {
    const r = await request.get("/api/ui/auth/me", { failOnStatusCode: false });
    if (r.ok()) return;
    if (Date.now() > deadline) throw new Error(`CRM not ready: ${r.status()}`);
    await new Promise((resolve) => setTimeout(resolve, 2000));
  }
}

async function apiLogin(request: APIRequestContext, username: string, password: string) {
  const me = await request.get("/api/ui/auth/me");
  const cookies = me.headers()["set-cookie"] ?? "";
  const token = /csrftoken=([^;]+)/.exec(cookies)?.[1] ?? "";
  const r = await request.post("/api/ui/auth/login", {
    data: { username, password },
    headers: { "X-CSRFToken": token },
  });
  expect(r.ok(), `login ${username}: ${r.status()} ${await r.text()}`).toBeTruthy();
}

test.describe.serial("Phase 3b-1 done criteria", () => {
  let original: { question_uz: string; answer_uz: string; uz_status: string } | null = null;

  test.beforeAll(async ({ request }) => {
    await waitForCrm(request);
    await apiLogin(request, ADMIN, ADMIN_PASSWORD!);
    const r = await request.get(`/api/ui/kb/entries/${ENTRY}`);
    expect(r.ok()).toBeTruthy();
    const body = await r.json();
    original = { question_uz: body.question_uz, answer_uz: body.answer_uz, uz_status: body.uz_status };
  });

  test.afterAll(async ({ request }) => {
    if (!original) return;
    await apiLogin(request, ADMIN, ADMIN_PASSWORD!);
    const state = await request.get("/api/ui/auth/me");
    const token = /csrftoken=([^;]+)/.exec(state.headers()["set-cookie"] ?? "")?.[1] ?? "";
    const restore = await request.put(`/api/ui/kb/entries/${ENTRY}/uz`, {
      data: { question_uz: original.question_uz, answer_uz: original.answer_uz },
      headers: { "X-CSRFToken": token },
    });
    expect(restore.ok()).toBeTruthy();
    if (original.uz_status === "approved") {
      const approve = await request.post(`/api/ui/kb/entries/${ENTRY}/approve-uz`, {
        headers: { "X-CSRFToken": token },
      });
      expect(approve.ok()).toBeTruthy();
    }
  });

  test("consultant saves an Uzbek draft, admin approves it, the list shows the status", async ({
    page,
  }) => {
    await login(page, CONSULTANT, CONSULTANT_PASSWORD!);
    await expect(page.getByTestId("kb-table")).toBeVisible();
    await page.screenshot({ path: "test-results/01-kb-list-consultant.png", fullPage: true });

    await page.goto(`/kb/${ENTRY}`);
    await expect(page.getByTestId("entry-title")).toContainText(`Q${ENTRY}`);
    await expect(page.getByTestId("question-ru")).not.toBeEmpty();
    // consultants never see the admin actions
    await expect(page.getByRole("button", { name: "Утвердить узбекский текст" })).toHaveCount(0);
    await page.locator("#question-uz").fill(DRAFT.question_uz);
    await page.locator("#answer-uz").fill(DRAFT.answer_uz);
    await page.getByRole("button", { name: "Сохранить черновик UZ" }).click();
    await expect(page.getByTestId("notice")).toHaveText("Черновик сохранён");
    await expect(page.getByTestId("events").locator("li").first()).toContainText(CONSULTANT);
    await page.screenshot({ path: "test-results/02-entry-draft-consultant.png", fullPage: true });
    await logout(page);

    await login(page, ADMIN, ADMIN_PASSWORD!);
    await page.goto(`/kb/${ENTRY}`);
    await expect(page.locator("#answer-uz")).toHaveValue(DRAFT.answer_uz);
    await page.getByRole("button", { name: "Утвердить узбекский текст" }).click();
    await expect(page.getByTestId("notice")).toHaveText("Узбекский текст утверждён");
    await page.screenshot({ path: "test-results/03-entry-approved-admin.png", fullPage: true });

    await page.goto(`/kb?uz_status=approved&q=${ENTRY}`);
    const row = page.locator(`[data-number="${ENTRY}"]`);
    await expect(row).toBeVisible();
    await expect(row).toContainText("утверждён");
    await page.screenshot({ path: "test-results/04-kb-list-approved.png", fullPage: true });
    await logout(page);
  });

  test("call page: recording plays and a KB number opens the entry", async ({ page, request }) => {
    await login(page, CONSULTANT, CONSULTANT_PASSWORD!);
    await page.goto("/calls");
    await expect(page.getByTestId("calls-table")).toBeVisible();

    await page.goto(`/calls/${CALL}`);
    await expect(page.getByTestId("call-title")).toContainText(`#${CALL}`);
    await expect(page.getByTestId("transcript")).toBeVisible();
    await page.screenshot({ path: "test-results/05-call-page.png", fullPage: true });

    const audio = page.getByTestId("recording");
    if ((await audio.count()) > 0) {
      const src = await audio.getAttribute("src");
      expect(src).toBe(`/api/ui/calls/${CALL}/recording`);
      const cookies = await page.context().cookies();
      const cookie = cookies.map((c) => `${c.name}=${c.value}`).join("; ");
      const stream = await request.get(src!, { headers: { Cookie: cookie, Range: "bytes=0-99" } });
      expect(stream.status()).toBe(206);
      expect(stream.headers()["content-type"]).toContain("audio/");
      const played = await audio.evaluate(async (el: HTMLAudioElement) => {
        el.muted = true;
        await el.play();
        await new Promise((r) => setTimeout(r, 500));
        const time = el.currentTime;
        el.pause();
        return { time, duration: el.duration };
      });
      expect(played.duration).toBeGreaterThan(0);
      expect(played.time).toBeGreaterThan(0);
    } else {
      test.info().annotations.push({ type: "note", description: `call #${CALL} has no recording` });
      await expect(page.getByText("Записи для этого звонка нет.")).toBeVisible();
    }

    const kbLink = page.getByTestId("transcript").getByRole("link", { name: /^Q\d+$/ }).first();
    await expect(kbLink).toBeVisible();
    const number = (await kbLink.textContent())!.replace("Q", "");
    await kbLink.click();
    await expect(page).toHaveURL(new RegExp(`/kb/${number}$`));
    await expect(page.getByTestId("entry-title")).toContainText(`Q${number}`);
    await page.screenshot({ path: "test-results/06-entry-from-call.png", fullPage: true });
  });
});
