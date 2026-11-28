// Phase 10: polish sweep over every screen, in English and Kiswahili, on a 1366x768 laptop and at
// 125% zoom (same CSS width as 1093x614). Per screen: no sideways overflow, no clipped labels,
// no axe WCAG A/AA violations, and (English, 100%) every control reachable with Tab.
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

type Lang = "en" | "sw";
const SIZES = { "1366x768": { width: 1366, height: 768 }, "125% zoom": { width: 1093, height: 614 } } as const;

async function pin(page: Page, code: string) {
  await expect(page.getByRole("button", { name: "1", exact: true })).toBeEnabled();
  for (const d of code) await page.getByRole("button", { name: d, exact: true }).click();
}

async function checkScreen(page: Page, screen: string, opts: { keyboard: boolean }) {
  await page.mouse.move(0, 0);
  await page.waitForTimeout(250); // let colour transitions finish before axe measures contrast

  // 1. Nothing wider than the window, and no clipped text in labels, buttons, headings or links.
  const overflow = await page.evaluate(() => {
    const out: string[] = [];
    if (document.documentElement.scrollWidth > innerWidth + 1) out.push(`page is ${document.documentElement.scrollWidth}px wide`);
    document.querySelectorAll<HTMLElement>("button, label, th, h1, h2, a, legend, option").forEach((el) => {
      const cs = getComputedStyle(el);
      if (cs.display === "inline" || el.clientWidth === 0 || el.closest(".truncate, .print-area, .sr-only")) return; // sr-only: hidden on purpose
      if (el.scrollWidth > el.clientWidth + 1) out.push(`clipped: "${el.textContent?.trim().slice(0, 40)}"`);
    });
    return out;
  });
  expect(overflow, `${screen}: layout`).toEqual([]);

  // 2. axe accessibility scan.
  const axe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  const problems = axe.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).slice(0, 3).join(", ")}`);
  expect(problems, `${screen}: accessibility`).toEqual([]);

  // 3. Keyboard: Tab reaches every visible, enabled control (one stop per radio group).
  if (opts.keyboard) {
    const missing = await page.evaluate(async () => {
      const controls = [...document.querySelectorAll<HTMLElement>("a[href], button, input, select, textarea")]
        .filter((el) => !(el as HTMLButtonElement).disabled && el.getClientRects().length > 0 && getComputedStyle(el).visibility !== "hidden")
        .filter((el) => !el.closest("dialog:not([open]), .print-area"));
      const groups = new Map<string, HTMLElement[]>();
      const singles: HTMLElement[] = [];
      for (const el of controls) {
        if (el instanceof HTMLInputElement && el.type === "radio") groups.set(el.name, [...(groups.get(el.name) ?? []), el]);
        else singles.push(el);
      }
      return { singles: singles.map((el, i) => { el.dataset.kb = `s${i}`; return el.dataset.kb; }),
        groups: [...groups.values()].map((g, i) => { g.forEach((el) => { el.dataset.kb = `g${i}`; }); return `g${i}`; }) };
    });
    const want = new Set([...missing.singles, ...missing.groups]);
    await page.locator("body").focus();
    await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur());
    const reached = new Set<string>();
    for (let i = 0; i < want.size + 15 && reached.size < want.size; i++) {
      await page.keyboard.press("Tab");
      const kb = await page.evaluate(() => (document.activeElement as HTMLElement | null)?.dataset.kb ?? null);
      if (kb) reached.add(kb);
    }
    const notReached = [...want].filter((k) => !reached.has(k));
    const names = await page.evaluate((ids) => ids.map((id) => {
      const el = document.querySelector<HTMLElement>(`[data-kb="${id}"]`);
      return el ? `${el.tagName.toLowerCase()} "${(el.getAttribute("aria-label") ?? el.textContent ?? "").trim().slice(0, 30)}"` : id;
    }), notReached);
    expect(names, `${screen}: not reachable with Tab`).toEqual([]);
  }
}

for (const lang of ["en", "sw"] as Lang[]) {
  for (const [sizeName, size] of Object.entries(SIZES)) {
    test(`every screen, ${lang}, ${sizeName}`, async ({ page }) => {
      test.setTimeout(120_000);
      const keyboard = lang === "en" && sizeName === "1366x768";
      await page.setViewportSize(size);
      await page.goto("/");
      await page.evaluate((l) => { localStorage.clear(); localStorage.setItem("mapokezi.lang", l); }, lang);
      await page.reload();
      const L = (en: string, sw: string) => (lang === "en" ? en : sw);
      const navTo = async (en: string, sw: string) => {
        await page.getByRole("navigation").getByRole("link", { name: L(en, sw), exact: true }).click();
      };

      await expect(page.getByRole("heading", { name: L("Staff sign in", "Kuingia kwa wafanyakazi") })).toBeVisible();
      await checkScreen(page, "login", { keyboard });
      await pin(page, "5555");

      await expect(page.getByRole("heading", { name: L("Today", "Leo") })).toBeVisible();
      await checkScreen(page, "dashboard", { keyboard });

      await navTo("Inbox", "Maombi");
      await expect(page.getByTestId("inbox-row").first()).toBeVisible();
      await checkScreen(page, "inbox", { keyboard });
      await page.getByRole("button", { name: L("Simulate SMS", "Jaribu SMS") }).click();
      await checkScreen(page, "inbox + simulate", { keyboard });

      for (const id of [1, 2, 4]) {
        await page.locator(`a[href="/requests/${id}"]`).first().click();
        await expect(page.getByRole("heading", { name: L(`Request #${id}`, `Ombi #${id}`) })).toBeVisible();
        if (id === 1) await expect(page.getByRole("radio").first()).toBeVisible();
        await checkScreen(page, `request ${id}`, { keyboard });
        await page.getByRole("link", { name: L("← Back to inbox", "← Rudi kwenye maombi") }).click();
      }

      await navTo("Check-in", "Kuwasili");
      await page.getByLabel(L("Phone number used for the booking", "Nambari ya simu iliyotumika kwenye miadi")).fill("0700000106");
      await page.getByRole("button", { name: L("Find", "Tafuta") }).click();
      await expect(page.getByTestId("booking-card")).toBeVisible();
      await checkScreen(page, "check-in booked", { keyboard });
      await page.getByRole("tab", { name: L("Walk-in", "Bila miadi") }).click();
      await checkScreen(page, "check-in walk-in", { keyboard });
      await page.getByLabel(L("Name", "Jina")).fill("Baraka");
      await page.getByRole("button", { name: L("Issue ticket", "Toa tiketi") }).click();
      await expect(page.getByTestId("ticket-code")).toBeVisible();
      await checkScreen(page, "ticket issued", { keyboard });

      await navTo("Counter", "Kaunta");
      await page.getByLabel(L("Room", "Chumba")).selectOption("1");
      await page.getByRole("button", { name: new RegExp(`^${L("Call next", "Ita anayefuata")}`) }).click();
      await expect(page.getByTestId("current-ticket")).toContainText("A01");
      await checkScreen(page, "counter", { keyboard });

      await navTo("Audit log", "Kumbukumbu");
      await expect(page.getByTestId("audit-row").first()).toBeVisible();
      await checkScreen(page, "audit", { keyboard });

      await page.evaluate(() => { history.pushState({}, "", "/display"); dispatchEvent(new PopStateEvent("popstate")); });
      await expect(page.getByTestId("now-serving").first()).toBeVisible();
      await checkScreen(page, "display board (start overlay)", { keyboard });
      await page.getByRole("button", { name: /Start board/ }).click();
      await checkScreen(page, "display board", { keyboard: false });
    });
  }
}
