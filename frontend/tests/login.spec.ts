// Phase 3: PIN login, role-based navigation and route guards (mock mode, fictional demo PINs).
import { expect, test, type Page } from "@playwright/test";

async function enterPin(page: Page, pin: string) {
  for (const d of pin) await page.getByRole("button", { name: d, exact: true }).click();
}

const navLinks = (page: Page) => page.getByRole("navigation", { name: "Main" }).getByRole("link");

test.beforeEach(async ({ page }) => {
  await page.goto("/");
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear(); });
  await page.reload();
});

test("protected page sends you to login", async ({ page }) => {
  await page.goto("/inbox");
  await expect(page.getByRole("heading", { name: "Staff sign in" })).toBeVisible();
  await expect(page.getByRole("navigation")).toHaveCount(0);
});

test("reception: lands on inbox, sees only reception screens", async ({ page }) => {
  await enterPin(page, "1111");
  await expect(page).toHaveURL(/\/inbox$/);
  await expect(navLinks(page)).toHaveText(["Inbox", "Check-in", "Display board ↗"]);
  await expect(page.getByText("Demo reception")).toBeVisible();
  // a screen for another role bounces back home
  await page.getByRole("link", { name: "Check-in" }).click();
  await expect(page).toHaveURL(/\/checkin$/);
});

test("counter: lands on counter and cannot open the inbox", async ({ page }) => {
  await enterPin(page, "2222");
  await expect(page).toHaveURL(/\/counter$/);
  await expect(navLinks(page)).toHaveText(["Counter"]);
  await page.evaluate(() => history.pushState({}, "", "/inbox"));
  await page.evaluate(() => dispatchEvent(new PopStateEvent("popstate")));
  await expect(page).toHaveURL(/\/counter$/);
});

test("admin: lands on dashboard, sees every screen", async ({ page }) => {
  await enterPin(page, "5555");
  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(navLinks(page)).toHaveText(["Inbox", "Check-in", "Counter", "Dashboard", "Audit log", "Display board ↗"]);
});

test("lab: no core screens yet", async ({ page }) => {
  await enterPin(page, "4444");
  await expect(page).toHaveURL(/\/no-screens$/);
  await expect(page.getByText("Your role has no screens")).toBeVisible();
});

test("wrong PIN: error, dots cleared, still on login", async ({ page }) => {
  await enterPin(page, "9999");
  await expect(page.getByRole("alert")).toHaveText("Wrong PIN. Try again.");
  await expect(page.getByRole("status", { name: "0 of 4 digits entered" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Staff sign in" })).toBeVisible();
});

test("five wrong PINs lock the pad", async ({ page }) => {
  for (let i = 0; i < 5; i++) {
    await enterPin(page, "9999");
    if (i < 4) await expect(page.getByRole("alert")).toHaveText("Wrong PIN. Try again.");
  }
  await expect(page.getByRole("alert")).toContainText("Too many tries");
  await expect(page.getByRole("button", { name: "1", exact: true })).toBeDisabled();
});

test("keyboard: number keys, Backspace and Escape work", async ({ page }) => {
  // keyboard.type doesn't auto-wait like click does: wait until the pad is rendered and listening
  await expect(page.getByRole("button", { name: "1", exact: true })).toBeEnabled();
  await page.keyboard.type("12");
  await expect(page.getByRole("status", { name: "2 of 4 digits entered" })).toBeVisible();
  await page.keyboard.press("Backspace");
  await expect(page.getByRole("status", { name: "1 of 4 digits entered" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("status", { name: "0 of 4 digits entered" })).toBeVisible();
  await page.keyboard.type("1111");
  await expect(page).toHaveURL(/\/inbox$/);
});

test("deep link: returns to the page you asked for, if your role allows it", async ({ page }) => {
  await page.goto("/checkin");
  await enterPin(page, "1111");
  await expect(page).toHaveURL(/\/checkin$/);

  await page.getByRole("button", { name: "Log out" }).click();
  await page.goto("/audit");
  await enterPin(page, "1111"); // reception may not see the audit log
  await expect(page).toHaveURL(/\/inbox$/);
});

test("logout clears the session; refresh also logs out (token in memory only)", async ({ page }) => {
  await enterPin(page, "1111");
  await expect(page).toHaveURL(/\/inbox$/);
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page.getByRole("heading", { name: "Staff sign in" })).toBeVisible();
  await page.goto("/inbox");
  await expect(page.getByRole("heading", { name: "Staff sign in" })).toBeVisible();

  await enterPin(page, "1111");
  await expect(page).toHaveURL(/\/inbox$/);
  await page.reload();
  await expect(page.getByRole("heading", { name: "Staff sign in" })).toBeVisible();
});

test("PIN and token are never stored in the browser or the URL", async ({ page }) => {
  await enterPin(page, "1111");
  await expect(page).toHaveURL(/\/inbox$/);
  expect(page.url()).not.toContain("1111");
  const stored = await page.evaluate(() => JSON.stringify({ ...localStorage, ...sessionStorage }) + document.cookie);
  expect(stored).not.toContain("1111");
  expect(stored).not.toContain("token");
});

test("login page works in Kiswahili", async ({ page }) => {
  await page.getByRole("button", { name: "sw" }).click();
  await expect(page.getByRole("heading", { name: "Kuingia kwa wafanyakazi" })).toBeVisible();
  await enterPin(page, "1111");
  await expect(page.getByRole("link", { name: "Maombi" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Toka" })).toBeVisible();
});

test("display board link opens in a new tab without opener access", async ({ page }) => {
  await enterPin(page, "1111");
  const link = page.getByRole("link", { name: "Display board ↗" });
  await expect(link).toHaveAttribute("target", "_blank");
  await expect(link).toHaveAttribute("rel", /noopener/);
});

test("after logout, the next person starts on their own home screen", async ({ page }) => {
  await enterPin(page, "1111");
  await page.getByRole("link", { name: "Check-in" }).click();
  await expect(page).toHaveURL(/\/checkin$/);
  await page.getByRole("tab", { name: "Walk-in" }).click();
  await page.getByLabel("Name").fill("Baraka");
  await page.getByRole("button", { name: "Issue ticket" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Ticket issued" })).toBeVisible();
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page.getByText("Ticket issued")).toHaveCount(0); // no toasts carried over
  await enterPin(page, "5555");
  await expect(page).toHaveURL(/\/dashboard$/);
});

test("a crafted 'return to' path can't redirect away after login", async ({ page }) => {
  await page.goto("/requests/%5C%5Cevil.example");
  await enterPin(page, "1111");
  await expect(page).toHaveURL(/localhost:\d+\/inbox$/);
});
