// Phase 9: dashboard tiles and the read-only audit log.
import { expect, test, type Page } from "@playwright/test";
import { API_URL } from "./global-setup";

async function login(page: Page, pin: string) {
  await expect(page.getByRole("button", { name: "1", exact: true })).toBeEnabled();
  for (const d of pin) await page.getByRole("button", { name: d, exact: true }).click();
}
async function fresh(page: Page, pin: string) {
  await page.goto("/");
  await page.evaluate(() => localStorage.clear());
  await page.reload();
  await login(page, pin);
}
const nav = (page: Page, name: string) => page.getByRole("navigation", { name: "Main" }).getByRole("link", { name, exact: true }).click();
const tile = (page: Page, label: string) => page.getByRole("group", { name: label });

test.describe("mock mode", () => {
  test("dashboard: computes what it can, shows — instead of inventing numbers", async ({ page }) => {
    await fresh(page, "5555");
    await expect(page).toHaveURL(/\/dashboard$/);
    await expect(tile(page, "Requests waiting")).toContainText("5");
    await expect(tile(page, "Dropped requests")).toContainText("0");
    await expect(tile(page, "Dropped requests")).not.toContainText("Needs attention");
    for (const label of ["Median time to confirm", "Median wait in queue", "Patients served per hour"]) {
      await expect(tile(page, label).getByLabel("No data yet")).toHaveText("—");
    }
  });

  test("only admin sees the dashboard and audit log", async ({ page }) => {
    await fresh(page, "1111");
    await page.goto("/audit"); // reload logs out; log in again with the deep link
    await login(page, "1111");
    await expect(page).toHaveURL(/\/inbox$/);
  });

  test("audit log records the demo flow, newest first, with who did it", async ({ page }) => {
    await fresh(page, "1111");
    await page.locator('a[href="/requests/1"]').click();
    await page.getByLabel("Name").fill("Wanjiru Kamau");
    await page.getByText("09:00").click();
    await page.getByRole("button", { name: "Confirm and send SMS" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Confirm and send SMS" }).click();
    await expect(page).toHaveURL(/\/inbox$/);
    await nav(page, "Check-in");
    await page.getByLabel("Phone number used for the booking").fill("0712345678");
    await page.getByRole("button", { name: "Find" }).click();
    await page.getByRole("button", { name: "Check in and issue ticket" }).click();
    await expect(page.getByTestId("ticket-code")).toHaveText("D007");

    await page.getByRole("button", { name: "Log out" }).click();
    await login(page, "5555");
    await nav(page, "Audit log");
    const rows = page.getByTestId("audit-row");
    await expect(rows.nth(0)).toContainText("login");
    await expect(rows.nth(0)).toContainText("Demo admin");
    await expect(rows.nth(1)).toContainText("checkin");
    await expect(rows.nth(1)).toContainText("D007");
    await expect(rows.nth(1)).toContainText("Demo reception");
    await expect(rows.nth(2)).toContainText("confirm");
    await expect(rows.nth(2)).toContainText("Request 1");
    await expect(rows.nth(3)).toContainText("update"); // the name edit was saved before booking
    await expect(rows.nth(4)).toContainText("login");

    // filters
    await page.getByLabel("Type").selectOption("ticket");
    await expect(rows).toHaveCount(1);
    await page.getByLabel("Type").selectOption("");
    await page.getByLabel("From").fill("2099-01-01");
    await expect(page.getByText("No entries for this filter.")).toBeVisible();

    // read only: nothing to edit or delete
    await page.getByLabel("From").fill("");
    await expect(rows.first()).toBeVisible();
    await expect(page.locator("main").getByRole("button")).toHaveCount(0);
  });

  test("audit details are shown as text, never run as HTML", async ({ page }) => {
    await fresh(page, "1111");
    await page.locator('a[href="/requests/1"]').click();
    await page.getByLabel("Name").fill('<img src=x onerror="window.__xss=1">');
    await page.getByRole("button", { name: "Save changes" }).click();
    await page.getByRole("button", { name: "Log out" }).click();
    await login(page, "5555");
    await nav(page, "Audit log");
    await expect(page.getByTestId("audit-row").filter({ hasText: "update" })).toContainText("<img src=x");
    expect(await page.evaluate(() => (window as unknown as { __xss?: number }).__xss)).toBeUndefined();
  });
});

test.describe("real-API mode (faked backend)", () => {
  test.use({ baseURL: API_URL });

  test.beforeEach(async ({ page }) => {
    await page.route("**/api/v1/auth/login", (r) => r.fulfill({ json: { token: "t-123", role: "admin", name: "Demo admin" } }));
    await page.routeWebSocket(/\/ws\/queue$/, () => {});
  });

  test("dashboard shows the backend's numbers, rounded; dropped > 0 is flagged with text, not colour alone", async ({ page }) => {
    let auth = "";
    await page.route("**/api/v1/dashboard", (r) => {
      auth = r.request().headers()["authorization"] ?? "";
      return r.fulfill({ json: { waiting_requests: 12, median_minutes_to_confirm: 18.4, dropped_requests: 2, median_wait_minutes: 14, served_per_hour: 23.25 } });
    });
    await page.goto("/");
    await login(page, "5555");
    await expect(tile(page, "Requests waiting")).toContainText("12");
    await expect(tile(page, "Median time to confirm")).toContainText("18 min");
    await expect(tile(page, "Patients served per hour")).toContainText("23.3");
    await expect(tile(page, "Dropped requests")).toContainText("2");
    await expect(tile(page, "Dropped requests")).toContainText("Needs attention");
    expect(auth).toBe("Bearer t-123"); // the in-memory token is sent
  });

  test("audit filters go to the backend as query parameters", async ({ page }) => {
    const urls: string[] = [];
    await page.route("**/api/v1/dashboard", (r) => r.fulfill({ json: { waiting_requests: 0, median_minutes_to_confirm: null, dropped_requests: 0, median_wait_minutes: null, served_per_hour: null } }));
    await page.route("**/api/v1/audit**", (r) => { urls.push(r.request().url()); return r.fulfill({ json: [] }); });
    await page.goto("/");
    await login(page, "5555");
    await nav(page, "Audit log");
    await page.getByLabel("Type").selectOption("ticket");
    await page.getByLabel("From").fill("2026-11-29");
    await expect.poll(() => urls.at(-1) ?? "").toMatch(/\/api\/v1\/audit\?entity=ticket&from=2026-11-2\dT\d\d%3A00%3A00\.000Z$/);
    expect(urls[0]).toMatch(/\/api\/v1\/audit$/);
  });

  test("an expired token (401) logs the user out and clears the screen", async ({ page }) => {
    let expired = false;
    await page.route("**/api/v1/dashboard", (r) => (expired
      ? r.fulfill({ status: 401, body: "token expired" })
      : r.fulfill({ json: { waiting_requests: 7, median_minutes_to_confirm: null, dropped_requests: 0, median_wait_minutes: null, served_per_hour: null } })));
    await page.goto("/");
    await login(page, "5555");
    await expect(tile(page, "Requests waiting")).toContainText("7");
    expired = true;
    await page.getByRole("button", { name: "Refresh" }).click();
    await expect(page.getByRole("heading", { name: "Staff sign in" })).toBeVisible();
    await expect(page.getByText("Requests waiting")).toHaveCount(0);
  });
});
