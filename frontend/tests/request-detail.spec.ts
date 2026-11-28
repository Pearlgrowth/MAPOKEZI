// Phase 5: request detail, slot picker, confirm and decline (mock mode).
import { expect, test, type Page } from "@playwright/test";

async function openRequest(page: Page, id: number) {
  await page.goto("/");
  await page.evaluate(() => localStorage.clear());
  await page.reload();
  for (const d of "1111") await page.getByRole("button", { name: d, exact: true }).click();
  await expect(page).toHaveURL(/\/inbox$/);
  await page.getByTestId("inbox-row").filter({ has: page.locator(`[href="/requests/${id}"]`) }).or(page.locator(`a[href="/requests/${id}"]`)).first().click();
  await expect(page.getByRole("heading", { name: `Request #${id}` })).toBeVisible();
}

const slotRadios = (page: Page) => page.getByRole("group", { name: "Free slots" }).getByRole("radio");
const confirmBtn = (page: Page) => page.getByRole("button", { name: "Confirm and send SMS" });

test("Wanjiru's draft: message, highlighted fields, OK fields", async ({ page }) => {
  await openRequest(page, 1);
  await expect(page.getByText("Habari, nataka kuona daktari wa sukari")).toBeVisible();
  const name = page.getByLabel("Name");
  await expect(name).toHaveValue("Wanjiru");
  await expect(name).toHaveAccessibleDescription(/CHECK · surname missing/);
  await expect(page.getByLabel("Phone")).toHaveAccessibleDescription("OK");
  await expect(page.getByLabel("Clinic")).toHaveValue("DIAB");
  await expect(page.getByLabel("Returning patient?")).toHaveAccessibleDescription(/CHECK · missing/);
});

test("editing a highlighted field marks it checked", async ({ page }) => {
  await openRequest(page, 1);
  await page.getByLabel("Name").fill("Wanjiru Kamau");
  await expect(page.getByLabel("Name")).toHaveAccessibleDescription("OK");
  await expect(page.getByRole("button", { name: "Save changes" })).toBeVisible();
});

test("slots: closest to Tuesday morning first, picked with the keyboard", async ({ page }) => {
  await openRequest(page, 1);
  await expect(slotRadios(page)).toHaveCount(6);
  // preference Tue 1 Dec morning (10:00): 10:30 and 09:00 are closest
  const first = slotRadios(page).first();
  await expect(first).toHaveAccessibleName(/10:30/);
  await expect(confirmBtn(page)).toBeDisabled();
  await first.focus();
  await page.keyboard.press("Space");
  await expect(first).toBeChecked();
  await page.keyboard.press("ArrowRight");
  await expect(slotRadios(page).nth(1)).toBeChecked();
  await expect(confirmBtn(page)).toBeEnabled();
});

test("confirm: dialog summary, cancel books nothing, confirm books and returns to inbox", async ({ page }) => {
  await openRequest(page, 1);
  await page.getByLabel("Name").fill("Wanjiru Kamau");
  await page.getByText("09:00").click();
  await confirmBtn(page).click();

  const dialog = page.getByRole("dialog", { name: "Book this slot?" });
  await expect(dialog).toContainText("Wanjiru Kamau");
  await expect(dialog).toContainText("Diabetes clinic");
  await expect(dialog).toContainText("09:00");
  await expect(dialog).toContainText("+254712345678");
  await dialog.getByRole("button", { name: "Cancel" }).click();
  await expect(page).toHaveURL(/\/requests\/1$/);

  await confirmBtn(page).click();
  await dialog.getByRole("button", { name: "Confirm and send SMS" }).click();
  await expect(page).toHaveURL(/\/inbox$/);
  const toast = page.getByRole("status").filter({ hasText: "Booked:" });
  await expect(toast).toContainText("Diabetes clinic. SMS sent.");
  await expect(toast).not.toContainText("Wanjiru"); // no names on shared screens
  await expect(page.getByText("4 waiting")).toBeVisible();

  // the edit was saved before booking, and the booked slot is gone
  await page.getByRole("button", { name: "Closed" }).click();
  await page.locator('a[href="/requests/1"]').click();
  await expect(page.getByLabel("Name")).toHaveValue("Wanjiru Kamau");
  await expect(page.getByText("This request is closed (Confirmed)")).toBeVisible();
  await expect(page.getByRole("button", { name: "Decline" })).toHaveCount(0);
});

test("a booked slot can't be booked twice", async ({ page }) => {
  await openRequest(page, 1);
  await page.getByText("09:00").click();
  await confirmBtn(page).click();
  await page.getByRole("dialog").getByRole("button", { name: "Confirm and send SMS" }).click();
  await expect(page).toHaveURL(/\/inbox$/);
  // open another request, switch it to the diabetes clinic: 09:00 Tue must no longer be offered
  await page.locator('a[href="/requests/5"]').click();
  await page.getByLabel("Clinic").selectOption("DIAB");
  await expect(slotRadios(page)).toHaveCount(5);
  await expect(page.getByRole("group", { name: "Free slots" })).not.toContainText("09:00");
});

test("urgent request: red call-now banner with the phone, no booking pressure", async ({ page }) => {
  await openRequest(page, 2);
  const banner = page.getByRole("alert").filter({ hasText: "call the patient now" });
  await expect(banner).toBeVisible();
  await expect(banner).toContainText("Never reply with medical advice");
  await expect(banner).toContainText("No phone number in the message");
  await page.getByLabel("Phone").fill("0700 000 999");
  await page.getByLabel("Phone").blur();
  await expect(page.getByLabel("Phone")).toHaveValue("+254700000999");
  await expect(banner.getByRole("link", { name: "+254700000999" })).toHaveAttribute("href", "tel:+254700000999");
});

test("no draft: manual form, parser retry, required fields gate the booking", async ({ page }) => {
  await openRequest(page, 4);
  await expect(page.getByText("No draft (parser offline or unsure)")).toBeVisible();
  await page.getByRole("button", { name: "Try the parser again" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Still no draft" })).toBeVisible();

  await expect(page.getByText("Choose a clinic to see free slots.")).toBeVisible();
  await page.getByLabel("Clinic").selectOption("EYE");
  await page.getByLabel("Preferred day").fill("2026-12-04");
  await page.getByLabel("Preferred time").selectOption("afternoon");
  await expect(slotRadios(page).first()).toHaveAccessibleName(/14:00/);
  await page.getByText("14:00").click();
  await expect(confirmBtn(page)).toBeDisabled(); // no name or phone yet
  await page.getByLabel("Name").fill("Otieno");
  await page.getByLabel("Phone").fill("12345");
  await expect(page.getByLabel("Phone")).toHaveAccessibleDescription(/use 07/);
  await expect(confirmBtn(page)).toBeDisabled();
  await page.getByLabel("Phone").fill("0700000104");
  await page.getByLabel("Phone").blur();
  await expect(confirmBtn(page)).toBeEnabled();
});

test("changing the clinic clears the chosen slot", async ({ page }) => {
  await openRequest(page, 1);
  await page.getByText("09:00").click();
  await expect(confirmBtn(page)).toBeEnabled();
  await page.getByLabel("Clinic").selectOption("HTN");
  await expect(page.getByRole("group", { name: "Free slots" }).getByRole("radio", { checked: true })).toHaveCount(0);
  await expect(confirmBtn(page)).toBeDisabled();
});

test("decline needs a reason; 'other' needs text", async ({ page }) => {
  await openRequest(page, 3);
  await page.getByRole("button", { name: "Decline" }).click();
  const dialog = page.getByRole("dialog", { name: "Decline this request?" });
  const go = dialog.getByRole("button", { name: "Decline" });
  await expect(dialog.getByRole("button", { name: "Cancel" })).toBeFocused(); // danger: starts on Cancel
  await expect(go).toBeDisabled();
  await dialog.getByLabel("Other").check();
  await expect(go).toBeDisabled();
  await dialog.getByLabel("Say why").fill("Patient called to cancel");
  await expect(go).toBeEnabled();
  await go.click();
  await expect(page).toHaveURL(/\/inbox$/);
  await expect(page.getByRole("status").filter({ hasText: "Request declined" })).toBeVisible();
  await expect(page.getByText("No bleeding")).toHaveCount(0);
});

test("unknown request id shows not found", async ({ page }) => {
  await openRequest(page, 1);
  await page.evaluate(() => { history.pushState({}, "", "/requests/999"); dispatchEvent(new PopStateEvent("popstate")); });
  await expect(page.getByText("Request not found.")).toBeVisible();
});

test("request detail in Kiswahili", async ({ page }) => {
  await openRequest(page, 1);
  await page.getByRole("button", { name: "sw" }).click();
  await expect(page.getByRole("heading", { name: "Ombi #1" })).toBeVisible();
  await expect(page.getByLabel("Jina")).toHaveAccessibleDescription(/KAGUA · jina la ukoo halipo/);
  await expect(page.getByRole("button", { name: "Thibitisha na utume SMS" })).toBeVisible();
});
