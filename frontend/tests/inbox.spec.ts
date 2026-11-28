// Phase 4: booking inbox (mock mode).
import { expect, test, type Page } from "@playwright/test";

async function loginAs(page: Page, pin: string) {
  await page.goto("/");
  await page.evaluate(() => localStorage.clear());
  await page.reload();
  for (const d of pin) await page.getByRole("button", { name: d, exact: true }).click();
}

const rows = (page: Page) => page.getByTestId("inbox-row");
const filter = (page: Page, name: string) =>
  page.getByRole("group", { name: "Filter requests" }).getByRole("button", { name, exact: true });

test.beforeEach(async ({ page }) => {
  await loginAs(page, "1111");
  await expect(page.getByRole("heading", { name: "Booking inbox" })).toBeVisible();
});

test("urgent pinned first, then check, then oldest first; closed hidden", async ({ page }) => {
  await expect(rows(page)).toHaveCount(5);
  const texts = await rows(page).allInnerTexts();
  expect(texts[0]).toContain("maumivu ya kifua"); // urgent, only 3 min old
  expect(texts[1]).toContain("No bleeding");       // check
  expect(texts[2]).toContain("eye clinic");        // 131 min
  expect(texts[3]).toContain("presha");            // 74 min
  expect(texts[4]).toContain("Wanjiru");           // 47 min
  await expect(page.getByText("Kiprono")).toHaveCount(0); // confirmed => closed
});

test("waiting counter and overdue count", async ({ page }) => {
  await expect(page.getByText("5 waiting")).toBeVisible();
  await expect(page.getByText("1 over 2 h")).toBeVisible();
});

test("pinned rows are marked by colour and label", async ({ page }) => {
  await expect(rows(page).nth(0)).toHaveClass(/border-l-urgent/);
  await expect(rows(page).nth(0).getByText("Urgent", { exact: true })).toBeVisible();
  await expect(rows(page).nth(0).getByText("Call now")).toBeVisible();
  await expect(rows(page).nth(1)).toHaveClass(/border-l-amber/);
  await expect(rows(page).nth(2)).toHaveClass(/border-l-transparent/);
});

test("filters: status views and channels combine", async ({ page }) => {
  await filter(page, "Urgent").click();
  await expect(rows(page)).toHaveCount(1);
  await filter(page, "Needs manual").click();
  await expect(rows(page)).toHaveCount(1);
  await expect(rows(page).first()).toContainText("eye clinic");
  await filter(page, "Closed").click();
  await expect(rows(page)).toHaveCount(1);
  await expect(rows(page).first()).toContainText("Kiprono");

  await filter(page, "All open").click();
  await filter(page, "SMS").click();
  await expect(rows(page)).toHaveCount(2);
  await filter(page, "Web").click();
  await filter(page, "Urgent").click();
  await expect(page.getByText("No requests here")).toBeVisible();
});

test("row opens the request detail", async ({ page }) => {
  await rows(page).filter({ hasText: "Wanjiru" }).click();
  await expect(page).toHaveURL(/\/requests\/1$/);
});

test("rows are reachable with the keyboard", async ({ page }) => {
  await rows(page).first().focus();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/requests\/2$/);
});

test("simulate SMS: sample fills the form, send adds a new row", async ({ page }) => {
  await page.getByRole("button", { name: "Simulate SMS" }).click();
  const send = page.getByRole("button", { name: "Send to inbox" });
  await expect(send).toBeDisabled();
  await page.getByRole("button", { name: "Negated danger" }).click();
  await expect(page.getByLabel("Message")).toHaveValue(/Sina maumivu/);
  await send.click();
  await expect(page.getByRole("status").filter({ hasText: "Simulated SMS added" })).toBeVisible();
  await expect(rows(page)).toHaveCount(6);
  await expect(page.getByText("6 waiting")).toBeVisible();
  const newRow = rows(page).filter({ hasText: "Sina maumivu" });
  await expect(newRow).toContainText("Simulated");
  await expect(newRow).toContainText("New");
  await expect(page.getByLabel("Message")).toHaveValue("");
});

test("patient text is shown as text, never run as HTML", async ({ page }) => {
  await page.getByRole("button", { name: "Simulate SMS" }).click();
  await page.getByLabel("Message").fill('<img src=x onerror="window.__xss=1">hello');
  await page.getByRole("button", { name: "Send to inbox" }).click();
  await expect(rows(page).filter({ hasText: "<img src=x" })).toHaveCount(1);
  expect(await page.evaluate(() => (window as unknown as { __xss?: number }).__xss)).toBeUndefined();
});

test("timer keeps ticking", async ({ page }) => {
  await page.clock.install();
  await loginAs(page, "1111");
  const wanjiru = rows(page).filter({ hasText: "Wanjiru" });
  await expect(wanjiru).toContainText("47 min");
  await page.clock.runFor(2 * 60_000);
  await expect(wanjiru).toContainText("49 min");
});

test("inbox in Kiswahili", async ({ page }) => {
  await page.getByRole("button", { name: "sw" }).click();
  await expect(page.getByRole("heading", { name: "Maombi ya miadi" })).toBeVisible();
  await expect(page.getByText("5 wanasubiri")).toBeVisible();
  await expect(rows(page).first()).toContainText("Dharura");
});

test("counter role cannot reach the inbox", async ({ page }) => {
  await page.getByRole("button", { name: "Log out" }).click();
  await loginAs(page, "2222");
  await page.goto("/inbox"); // full reload logs out (token in memory), so log in again with a deep link
  for (const d of "2222") await page.getByRole("button", { name: d, exact: true }).click();
  await expect(page).toHaveURL(/\/counter$/);
});
