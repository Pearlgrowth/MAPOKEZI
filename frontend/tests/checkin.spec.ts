// Phase 6: check-in and ticket print (mock mode).
import { expect, test, type Page } from "@playwright/test";

async function login(page: Page) {
  await page.goto("/");
  await page.evaluate(() => localStorage.clear());
  await page.reload();
  for (const d of "1111") await page.getByRole("button", { name: d, exact: true }).click();
  await expect(page).toHaveURL(/\/inbox$/);
}

async function goCheckin(page: Page) {
  await page.getByRole("link", { name: "Check-in", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Check-in" })).toBeVisible();
}

const phoneBox = (page: Page) => page.getByLabel("Phone number used for the booking");
const code = (page: Page) => page.getByTestId("ticket-code");

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => { (window as unknown as { __printed: number }).__printed = 0; window.print = () => { (window as unknown as { __printed: number }).__printed++; }; });
  await login(page);
  await goCheckin(page);
});

test("booked patient: find by phone, check in, ticket shows code but no name", async ({ page }) => {
  await expect(phoneBox(page)).toBeFocused();
  await phoneBox(page).fill("0700 000 106");
  await page.getByRole("button", { name: "Find" }).click();
  await expect(phoneBox(page)).toHaveValue("+254700000106");
  const card = page.getByTestId("booking-card");
  await expect(card).toContainText("Kiprono");
  await expect(card).toContainText("Hypertension clinic");
  await expect(card.getByLabel("Queue")).toHaveValue("HTN");
  await card.getByRole("button", { name: "Check in and issue ticket" }).click();

  await expect(code(page)).toHaveText("H001");
  await expect(page.getByText("Position 1 in line")).toBeVisible();
  const ticket = page.getByTestId("ticket-preview");
  await expect(ticket).toContainText("H001");
  await expect(ticket).toContainText("Takriban dakika 8"); // Kiprono wrote in Kiswahili
  await expect(ticket).not.toContainText("Kiprono");
  // inclusive: says to watch OR listen, shows how the number sounds, points to help
  await expect(ticket).toContainText("Angalia skrini au sikiliza nambari yako ikiitwa.");
  await expect(ticket).toContainText("Utasikia: “H 0 0 1”");
  await expect(ticket).toContainText("Uliza mapokezi");
  await expect(page.getByText("Read the number aloud to the patient")).toBeVisible();
  await page.getByLabel("Ticket language").selectOption("en");
  await expect(ticket).toContainText("Watch the screen or listen for your number to be called.");
  await expect(ticket).toContainText("You will hear: “H 0 0 1”");
  await page.getByRole("button", { name: "Print ticket" }).click();
  expect(await page.evaluate(() => (window as unknown as { __printed: number }).__printed)).toBe(1);
});

test("a booking can only be checked in once", async ({ page }) => {
  await phoneBox(page).fill("0700000106");
  await page.getByRole("button", { name: "Find" }).click();
  await page.getByRole("button", { name: "Check in and issue ticket" }).click();
  await expect(code(page)).toHaveText("H001");
  await page.getByRole("button", { name: "Next patient" }).click();
  await phoneBox(page).fill("0700000106");
  await page.getByRole("button", { name: "Find" }).click();
  await expect(page.getByText("No booking found for this number today")).toBeVisible();
});

test("demo story: Wanjiru books from the inbox, then checks in as D007", async ({ page }) => {
  await page.getByRole("link", { name: "Inbox" }).click();
  await page.locator('a[href="/requests/1"]').click();
  await page.getByText("09:00").click();
  await page.getByRole("button", { name: "Confirm and send SMS" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Confirm and send SMS" }).click();
  await expect(page).toHaveURL(/\/inbox$/);

  await goCheckin(page);
  await phoneBox(page).fill("0712 345 678");
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("booking-card")).toContainText("Diabetes clinic");
  await page.getByRole("button", { name: "Check in and issue ticket" }).click();
  await expect(code(page)).toHaveText("D007");
});

test("unknown phone: no booking, suggests walk-in; invalid phone can't search", async ({ page }) => {
  await phoneBox(page).fill("12345");
  await expect(page.getByRole("button", { name: "Find" })).toBeDisabled();
  await phoneBox(page).fill("0700000999");
  await page.getByRole("button", { name: "Find" }).click();
  await expect(page.getByText("register as a walk-in")).toBeVisible();
});

test("walk-in: name required, staff-set urgent priority shown on the ticket", async ({ page }) => {
  await page.getByRole("tab", { name: "Walk-in" }).click();
  const issue = page.getByRole("button", { name: "Issue ticket" });
  await expect(issue).toBeDisabled();
  await page.getByLabel("Name").fill("Baraka");
  await page.getByLabel("Phone (optional)").fill("123");
  await expect(issue).toBeDisabled();
  await page.getByLabel("Phone (optional)").fill("");
  await expect(page.getByLabel("Queue")).toHaveValue("GOPD");
  await page.getByLabel("Urgent").check();
  await issue.click();
  await expect(code(page)).toHaveText("A016");
  await expect(page.getByText("Position 1 in line")).toBeVisible(); // urgent goes to the front
  await expect(page.getByText("Urgent", { exact: true })).toBeVisible();
});

test("next patient resets the forms with the phone box ready", async ({ page }) => {
  await page.getByRole("tab", { name: "Walk-in" }).click();
  await page.getByLabel("Name").fill("Baraka");
  await page.getByRole("button", { name: "Issue ticket" }).click();
  await page.getByRole("button", { name: "Next patient" }).click();
  await page.getByRole("tab", { name: "Booked patient" }).click();
  await expect(phoneBox(page)).toHaveValue("");
});

test("paper width setting changes the ticket and is remembered", async ({ page }) => {
  await page.getByRole("tab", { name: "Walk-in" }).click();
  await page.getByLabel("Name").fill("Baraka");
  await page.getByRole("button", { name: "Issue ticket" }).click();
  const ticket = page.getByTestId("ticket-preview").locator(".ticket-print");
  const w80 = (await ticket.boundingBox())!.width;
  await page.getByLabel("Paper").selectOption("58");
  const w58 = (await ticket.boundingBox())!.width;
  expect(w58).toBeLessThan(w80);
  expect(await page.evaluate(() => localStorage.getItem("mapokezi.paper"))).toBe("58");
});

test("printing shows only the ticket, not the screen around it", async ({ page }) => {
  await page.getByRole("tab", { name: "Walk-in" }).click();
  await page.getByLabel("Name").fill("Baraka");
  await page.getByRole("button", { name: "Issue ticket" }).click();
  await expect(page.getByTestId("ticket-printout")).toBeHidden(); // print copy is invisible on screen
  await page.emulateMedia({ media: "print" });
  await expect(page.getByTestId("ticket-printout")).toContainText("A016");
  await expect(page.getByTestId("ticket-printout")).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Main" })).toBeHidden();
  await expect(page.getByRole("button", { name: "Next patient" })).toBeHidden();
  // the page is only as tall as the ticket, so a receipt printer doesn't feed blank paper
  const height = await page.evaluate(() => document.body.getBoundingClientRect().height);
  expect(height).toBeLessThan(500);
});

test("check-in in Kiswahili", async ({ page }) => {
  await page.getByRole("button", { name: "sw" }).click();
  await expect(page.getByRole("tab", { name: "Mgonjwa mwenye miadi" })).toBeVisible();
  await page.getByRole("tab", { name: "Bila miadi" }).click();
  await expect(page.getByRole("button", { name: "Toa tiketi" })).toBeVisible();
});
