// Phase 1-2: tokens and building blocks, exercised through /dev/components.
import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.goto("/dev/components");
  await page.evaluate(() => localStorage.clear());
  await page.reload();
});

test("design tokens are applied to the page", async ({ page }) => {
  const bg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  expect(bg).toBe("rgb(245, 246, 248)"); // --color-paper (Jacaranda theme)
  const size = await page.evaluate(() => getComputedStyle(document.body).fontSize);
  expect(size).toBe("17px"); // --text-body
});

test("language toggle switches labels and remembers the choice", async ({ page }) => {
  await expect(page.getByText("Urgent", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "sw" }).click();
  await expect(page.getByRole("button", { name: "sw" })).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByText("Dharura", { exact: true })).toBeVisible();
  await expect(page.getByText("Rasimu")).toBeVisible();
  await page.reload();
  await expect(page.getByText("Dharura", { exact: true })).toBeVisible();
  // only the UI preference is stored
  expect(await page.evaluate(() => Object.keys(localStorage))).toEqual(["mapokezi.lang"]);
});

test("pills: normal renders nothing, others display in capitals", async ({ page }) => {
  for (const label of ["Urgent", "Check", "Priority"]) {
    await expect(page.getByText(label, { exact: true })).toHaveCSS("text-transform", "uppercase");
  }
  await expect(page.getByText("Normal", { exact: true })).toHaveCount(0);
});

test("field: editable, CHECK marker linked for screen readers", async ({ page }) => {
  const name = page.getByLabel("Name");
  await expect(name).toHaveAttribute("aria-invalid", "true");
  await expect(name).toHaveAccessibleDescription(/CHECK · surname missing/);
  await name.fill("Wanjiru Kamau");
  await expect(name).toHaveValue("Wanjiru Kamau");
  await expect(page.getByLabel("Phone")).not.toHaveAttribute("aria-invalid", "true");
});

test("toast appears and disappears", async ({ page }) => {
  await page.getByRole("button", { name: "Show toast" }).click();
  const toast = page.getByRole("status").filter({ hasText: "SMS sent" });
  await expect(toast).toBeVisible();
  await expect(toast).toHaveCount(0, { timeout: 6000 });
  await page.getByRole("button", { name: "Show error toast" }).click();
  await expect(page.getByRole("alert")).toContainText("Slot already taken");
});

test("confirm dialog: Esc and Cancel do nothing, Confirm acts", async ({ page }) => {
  const dialog = page.getByRole("dialog", { name: "Book this slot?" });
  await page.getByRole("button", { name: "Open confirm" }).click();
  await expect(dialog).toBeVisible();
  await expect(dialog.getByRole("button", { name: "Confirm and send SMS" })).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(page.getByText("Booked (preview only)")).toHaveCount(0);

  await page.getByRole("button", { name: "Open confirm" }).click();
  await dialog.getByRole("button", { name: "Cancel" }).click();
  await expect(dialog).toBeHidden();
  await expect(page.getByText("Booked (preview only)")).toHaveCount(0);

  await page.getByRole("button", { name: "Open confirm" }).click();
  await dialog.getByRole("button", { name: "Confirm and send SMS" }).click();
  await expect(page.getByText("Booked (preview only)")).toBeVisible();
});

test("timer badge keeps counting from the API age", async ({ page }) => {
  await page.clock.install();
  await page.goto("/dev/components");
  await expect(page.getByText("12 min", { exact: true })).toBeVisible();
  await page.clock.runFor(5 * 60_000);
  await expect(page.getByText("17 min", { exact: true })).toBeVisible();
});

test("buttons meet 44px touch target", async ({ page }) => {
  const box = await page.getByRole("button", { name: "Primary" }).boundingBox();
  expect(box!.height).toBeGreaterThanOrEqual(44);
});
