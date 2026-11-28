// Phase 10: the core still works with CLAUDE_ENABLED=false and SMS_ENABLED=false (README 16, 30),
// plus empty and error states. Real-API mode: Playwright plays the backend.
import { expect, test, type Page } from "@playwright/test";
import { API_URL } from "./global-setup";

test.use({ baseURL: API_URL });

const REQUEST = {
  id: 9, channel: "sms", raw_text: "Nataka kliniki ya macho Ijumaa mchana. Otieno 0700 000 104",
  status: "needs_manual", priority: "normal", age_minutes: 12, sla_colour: "green",
  created_at: "2026-11-29T08:00:00", parsed: null, // Claude off: no draft
};
const SLOT = { id: 401, clinic: "EYE", doctor: "Dr. Kaur (fictional)", start_at: "2026-12-04T14:00:00", end_at: "2026-12-04T14:20:00" };

async function backend(page: Page, opts: { list?: unknown; listStatus?: number } = {}) {
  const calls: { method: string; url: string; body: unknown }[] = [];
  await page.routeWebSocket(/\/ws\/queue$/, () => {});
  await page.route("**/api/v1/**", async (r) => {
    const req = r.request();
    const url = new URL(req.url());
    const path = url.pathname.replace("/api/v1", "");
    calls.push({ method: req.method(), url: path + url.search, body: req.postDataJSON?.() ?? null });
    if (path === "/auth/login") return r.fulfill({ json: { token: "t", role: "reception", name: "Demo reception" } });
    if (path === "/health") return r.fulfill({ json: { status: "ok", claude: "disabled", sms: "disabled", demo_mode: false } });
    if (path === "/requests" && req.method() === "GET") {
      return opts.listStatus ? r.fulfill({ status: opts.listStatus, body: "down" }) : r.fulfill({ json: opts.list ?? [REQUEST] });
    }
    if (path === "/requests/9" && req.method() === "GET") return r.fulfill({ json: REQUEST });
    if (path === "/requests/9" && req.method() === "PATCH") return r.fulfill({ json: { ...REQUEST, status: "drafted", parsed: (req.postDataJSON() as { parsed: unknown }).parsed } });
    if (path === "/slots") return r.fulfill({ json: [SLOT] });
    if (path === "/requests/9/confirm") return r.fulfill({ json: { ...REQUEST, status: "confirmed" } });
    return r.fulfill({ status: 404, body: "not faked" });
  });
  await page.goto("/");
  await expect(page.getByRole("button", { name: "1", exact: true })).toBeEnabled();
  for (const d of "1111") await page.getByRole("button", { name: d, exact: true }).click();
  return calls;
}

test("Claude and SMS off: manual entry, honest wording, booking still works", async ({ page }) => {
  const calls = await backend(page);
  await expect(page.getByRole("heading", { name: "Booking inbox" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Simulate SMS" })).toHaveCount(0); // demo mode off

  await page.locator('a[href="/requests/9"]').click();
  await expect(page.getByText("No draft (parser offline or unsure)")).toBeVisible();
  await page.getByLabel("Name").fill("Otieno");
  await page.getByLabel("Phone").fill("0700 000 104");
  await page.getByLabel("Phone").blur();
  await page.getByLabel("Clinic").selectOption("EYE");
  await page.getByText("14:00").click();
  // SMS is off, so the button and dialog say so instead of promising an SMS
  await expect(page.getByRole("button", { name: "Confirm and send SMS" })).toHaveCount(0);
  await page.getByRole("button", { name: "Confirm booking" }).click();
  const dialog = page.getByRole("dialog", { name: "Book this slot?" });
  await expect(dialog).toContainText("SMS is off. Tell the patient yourself.");
  await dialog.getByRole("button", { name: "Confirm booking" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Booked:" })).toContainText("Eye clinic. SMS is off.");

  // staff's manual entry is saved first, then the booking: exactly one confirm, with the chosen slot
  const writes = calls.filter((c) => c.method !== "GET");
  expect(writes.map((c) => `${c.method} ${c.url}`)).toEqual(["POST /auth/login", "PATCH /requests/9", "POST /requests/9/confirm"]);
  expect((writes[1].body as { parsed: { patient_name: string; phone: string } }).parsed).toMatchObject({ patient_name: "Otieno", phone: "+254700000104" });
  expect(writes[2].body).toEqual({ slot_id: 401 });
});

test("empty inbox says so", async ({ page }) => {
  await backend(page, { list: [] });
  await expect(page.getByText("No requests here. Nothing is waiting.")).toBeVisible();
  await expect(page.getByText("0 waiting")).toBeVisible();
});

test("inbox error is shown, not a blank screen", async ({ page }) => {
  await backend(page, { listStatus: 503 });
  // one retry only, so staff see the problem quickly instead of a long "Loading…"
  await expect(page.getByRole("alert")).toContainText("Could not load the inbox", { timeout: 4_000 });
});

test("check-in booking search error is shown", async ({ page }) => {
  await backend(page, { listStatus: 503 });
  await page.getByRole("link", { name: "Check-in", exact: true }).click();
  await page.getByLabel("Phone number used for the booking").fill("0700000104");
  await page.getByRole("button", { name: "Find" }).click();
  await expect(page.getByRole("alert")).toContainText("Could not search bookings", { timeout: 4_000 });
});
