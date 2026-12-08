import { test, expect } from "@playwright/test";
// Needs: backend running on :8000 with the seeded factory (python -m seed.seed_sample_factory) and the frontend (npm run dev).
test.beforeEach(async ({ page }) => {
  // skip the first-run tour so the flow is deterministic
  await page.addInitScript(() => localStorage.setItem("ipo_tour_done_v2", "e2e"));
});

test("workspace → review → confirm → results → scenarios", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /Demo Factory/ }).first().click();
  await expect(page.getByText(/Start here|ابدأ من هنا/)).toBeVisible();
  await page.getByRole("link", { name: /Review|المراجعة/ }).click();
  const run = page.getByRole("button", { name: /Confirm & run optimization|تأكيد وتشغيل/ });
  await expect(run).toBeDisabled();
  for (const box of await page.getByRole("checkbox").all()) if (!(await box.isChecked())) await box.check();
  await expect(run).toBeEnabled();
  await run.click();
  await expect(page).toHaveURL(/\/runs\//, { timeout: 60_000 });
  await expect(page.getByText(/خطة مثلى|خطة صالحة|Optimal plan|Feasible plan/).first()).toBeVisible();
  await expect(page.getByText(/Production plan|خطة الإنتاج/)).toBeVisible();
  await page.getByRole("link", { name: /Compare|قارن/ }).click();
  await expect(page.getByText(/Metrics|المقاييس/)).toBeVisible({ timeout: 30_000 });
});

test("tour opens on first visit and can be closed", async ({ page }) => {
  await page.addInitScript(() => localStorage.removeItem("ipo_tour_done_v2"));
  await page.goto("/");
  await page.getByRole("button", { name: /Demo Factory/ }).first().click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  await dialog.getByRole("button", { name: /Next|التالي/ }).click();
  await dialog.getByRole("button", { name: /Skip|تخطّي/ }).click();
  await expect(dialog).toBeHidden();
});
