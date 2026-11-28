// Phase 7: counter screen (mock mode). Nurse (3333) can use both check-in and counter.
import { expect, test, type Page } from "@playwright/test";

async function login(page: Page, pin = "3333") {
  await page.goto("/");
  await page.evaluate(() => localStorage.clear());
  await page.reload();
  for (const d of pin) await page.getByRole("button", { name: d, exact: true }).click();
}
const nav = (page: Page, name: string) => page.getByRole("navigation", { name: "Main" }).getByRole("link", { name, exact: true }).click();
const room = (page: Page, label: string) => page.getByLabel("Room").selectOption({ label });
const current = (page: Page) => page.getByTestId("current-ticket");
const btn = (page: Page, name: string) => page.getByRole("button", { name: new RegExp(`^${name}`) });

async function walkIn(page: Page, name: string, lane: string, urgent = false) {
  await nav(page, "Check-in");
  await page.getByRole("tab", { name: "Walk-in" }).click();
  await page.getByLabel("Name").fill(name);
  await page.getByLabel("Queue").selectOption(lane);
  if (urgent) await page.getByLabel("Urgent").check();
  await page.getByRole("button", { name: "Issue ticket" }).click();
  const code = await page.getByTestId("ticket-code").innerText();
  await page.getByRole("button", { name: "Next patient" }).click();
  return code;
}

test.beforeEach(async ({ page }) => { await login(page); });

test("pick a room: remembered on this PC, shows who is with the doctor", async ({ page }) => {
  await nav(page, "Counter");
  await expect(page.getByText("Choose your room to start.")).toBeVisible();
  await room(page, "Room 3 · Diabetes clinic");
  await expect(page.getByRole("heading", { name: "Room 3 · Diabetes clinic" })).toBeVisible();
  await expect(current(page)).toContainText("D006");
  await expect(current(page)).toContainText("With the patient");
  // only Done makes sense while serving
  await expect(btn(page, "Done")).toBeEnabled();
  for (const b of ["Call next", "Recall", "Skip", "Start"]) await expect(btn(page, b)).toBeDisabled();
  expect(await page.evaluate(() => localStorage.getItem("mapokezi.room"))).toBe("3");
  await expect(page.getByRole("option", { name: /Room 6.*closed/ })).toBeDisabled();
});

test("Done, then Call next on an empty queue says nobody is waiting", async ({ page }) => {
  await nav(page, "Counter");
  await room(page, "Room 3 · Diabetes clinic");
  await btn(page, "Done").click();
  await expect(current(page)).toContainText("Nobody called");
  await btn(page, "Call next").click();
  await expect(current(page)).toContainText("Nobody is waiting");
});

test("demo flow: check in D007, call, start, done", async ({ page }) => {
  expect(await walkIn(page, "Baraka", "DIAB")).toBe("D007");
  await nav(page, "Counter");
  await room(page, "Room 3 · Diabetes clinic");
  await btn(page, "Done").click(); // finish D006 first
  await expect(page.getByTestId("next-list")).toContainText("D007");
  await btn(page, "Call next").click();
  await expect(current(page)).toContainText("D007");
  await expect(current(page)).toContainText("Called, waiting for the patient");
  await expect(current(page)).not.toContainText("Baraka"); // codes only
  await btn(page, "Start").click();
  await expect(current(page)).toContainText("With the patient");
  await btn(page, "Done").click();
  await expect(current(page)).toContainText("Nobody called");
});

test("recall three times, then confirm no-show", async ({ page }) => {
  await nav(page, "Counter");
  await room(page, "Room 1 · General outpatient");
  await btn(page, "Call next").click();
  await expect(current(page)).toContainText("A014");
  for (let i = 1; i <= 3; i++) {
    await btn(page, "Recall").click();
    await expect(current(page)).toContainText(`Recalls: ${i} of 3`);
  }
  await btn(page, "Recall").click();
  const dialog = page.getByRole("dialog", { name: "Mark as no-show?" });
  await expect(dialog).toContainText("A014 has been called 3 times");
  await expect(dialog.getByRole("button", { name: "Cancel" })).toBeFocused();
  await dialog.getByRole("button", { name: "Cancel" }).click();
  await expect(current(page)).toContainText("A014");

  await btn(page, "Recall").click();
  await dialog.getByRole("button", { name: "Mark no-show" }).click();
  await expect(page.getByRole("status").filter({ hasText: "A014 marked as no-show" })).toBeVisible();
  await expect(current(page)).toContainText("Nobody called");
  await expect(page.getByTestId("next-list")).not.toContainText("A014");
});

test("skip sends the ticket back into the line", async ({ page }) => {
  await nav(page, "Counter");
  await room(page, "Room 1 · General outpatient");
  await btn(page, "Call next").click();
  await expect(current(page)).toContainText("A014");
  await expect(page.getByTestId("next-list")).not.toContainText("A014");
  await btn(page, "Skip").click();
  await expect(page.getByTestId("next-list")).toContainText("A014");
  await expect(current(page)).toContainText("Nobody called");
});

test("staff-marked urgent walk-in is called first", async ({ page }) => {
  const code = await walkIn(page, "Zawadi", "GOPD", true);
  expect(code).toBe("A016");
  await nav(page, "Counter");
  await room(page, "Room 1 · General outpatient");
  await expect(page.getByTestId("next-list").locator("li").first()).toContainText("A016");
  await btn(page, "Call next").click();
  await expect(current(page)).toContainText("A016");
  await expect(current(page)).toContainText("Urgent");
});

test("two rooms on one queue never get the same ticket", async ({ page }) => {
  await nav(page, "Counter");
  await room(page, "Room 1 · General outpatient");
  await btn(page, "Call next").click();
  await expect(current(page)).toContainText("A014");
  await room(page, "Room 2 · General outpatient");
  await expect(current(page)).toContainText("Nobody called");
  await btn(page, "Call next").click();
  await expect(current(page)).toContainText("A015");
});

test("keyboard shortcuts work, including right after clicking a button", async ({ page }) => {
  await nav(page, "Counter");
  await room(page, "Room 1 · General outpatient");
  // Like a person, press each key only once its button is ready (keys follow the same rules as buttons).
  const press = async (key: string, button: string) => {
    await expect(btn(page, button)).toBeEnabled();
    await page.keyboard.press(key);
  };
  await page.locator("h1").click(); // move focus off the select
  await press("n", "Call next");
  await expect(current(page)).toContainText("A014");
  await btn(page, "Recall").click(); // focus is now on a button
  await expect(current(page)).toContainText("Recalls: 1 of 3");
  await press("s", "Skip");
  await expect(current(page)).toContainText("Nobody called");
  await press("n", "Call next");
  await expect(current(page)).toContainText("A015");
  await page.locator("h1").click();
  await press("Enter", "Start");
  await expect(current(page)).toContainText("With the patient");
  await press("d", "Done");
  await expect(current(page)).toContainText("Nobody called");
});

test("shortcuts are ignored while choosing a room", async ({ page }) => {
  await nav(page, "Counter");
  await room(page, "Room 1 · General outpatient");
  await page.getByLabel("Room").focus();
  await page.keyboard.press("n");
  await expect(current(page)).toContainText("Nobody called");
});

test("reception cannot open the counter", async ({ page }) => {
  await page.getByRole("button", { name: "Log out" }).click();
  await page.goto("/counter");
  for (const d of "1111") await page.getByRole("button", { name: d, exact: true }).click();
  await expect(page).toHaveURL(/\/inbox$/);
});

test("counter in Kiswahili", async ({ page }) => {
  await nav(page, "Counter");
  await page.getByRole("button", { name: "sw" }).click();
  await page.getByLabel("Chumba").selectOption({ label: "Room 1 · Wagonjwa wa nje" });
  await expect(btn(page, "Ita anayefuata")).toBeEnabled();
  await expect(page.getByText("Wanaofuata")).toBeVisible();
});
