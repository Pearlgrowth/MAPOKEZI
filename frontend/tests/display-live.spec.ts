// Phase 8: live display board in real-API mode (mocks off). Playwright plays the backend:
// /api/v1/display is answered from `board`, and /ws/queue is a fake socket we control.
import { expect, test, type Page, type WebSocketRoute } from "@playwright/test";
import { API_URL } from "./global-setup";

type Board = { now_serving: { code: string; counter: string; called_at?: string }[]; next_up: string[] };

test.use({ baseURL: API_URL });

let board: Board;
let socket: WebSocketRoute | null;

async function setup(page: Page, opts: { ws: "accept" | "refuse"; voices?: string[] }) {
  board = { now_serving: [{ code: "D006", counter: "Room 3", called_at: "t0" }], next_up: ["A014", "A015"] };
  socket = null;
  // Stub sound and speech so we can see what the board would play.
  await page.addInitScript((voices) => {
    const w = window as unknown as Record<string, unknown>;
    w.__spoken = [] as { text: string; lang: string }[];
    w.__chimes = 0;
    Object.defineProperty(window, "speechSynthesis", {
      value: {
        speak: (u: SpeechSynthesisUtterance) => (w.__spoken as unknown[]).push({ text: u.text, lang: u.lang }),
        getVoices: () => voices.map((lang) => ({ lang, name: lang })),
        cancel: () => {},
      },
    });
    const node = () => ({ connect: () => node(), gain: { setValueAtTime() {}, exponentialRampToValueAtTime() {} } });
    w.AudioContext = class {
      currentTime = 0;
      destination = {};
      resume() { return Promise.resolve(); }
      createGain() { return node(); }
      createOscillator() {
        return { frequency: { value: 0 }, connect: () => node(), start: () => { (w.__chimes as number)++; }, stop() {} };
      }
    };
  }, opts.voices ?? ["en-GB"]);
  await page.route("**/api/v1/display", (r) => r.fulfill({ json: board }));
  await page.routeWebSocket(/\/ws\/queue$/, (ws) => {
    if (opts.ws === "refuse") { ws.close(); return; }
    socket = ws; // accepted: never connected to a real server
  });
}

const spoken = (page: Page) => page.evaluate(() => (window as unknown as { __spoken: { text: string; lang: string }[] }).__spoken);
const chimes = (page: Page) => page.evaluate(() => (window as unknown as { __chimes: number }).__chimes);
const cards = (page: Page) => page.getByTestId("now-serving");
const notify = () => socket!.send(JSON.stringify({ type: "queue_changed" }));

async function callTicket(page: Page, code: string, counter: string, at: string) {
  board.now_serving = [...board.now_serving.filter((n) => n.code !== code), { code, counter, called_at: at }];
  board.next_up = board.next_up.filter((c) => c !== code);
  notify();
  await expect(cards(page).filter({ hasText: code })).toBeVisible();
}

test("board layout: codes and rooms, next five, clock, start overlay", async ({ page }) => {
  await setup(page, { ws: "accept" });
  board.next_up = ["A014", "A015", "D007", "H001", "M001", "A016", "A017"];
  await page.goto("/display");
  await expect(cards(page)).toHaveCount(1);
  await expect(cards(page).first()).toContainText("D006");
  await expect(cards(page).first()).toContainText("Room 3");
  await expect(page.getByTestId("next-up").locator("span")).toHaveText(["A014", "A015", "D007", "H001", "M001"]);
  await expect(page.getByTestId("clock")).toHaveText(/^\d{2}:\d{2}$/);
  await expect(page.getByRole("navigation")).toHaveCount(0);
  await page.getByRole("button", { name: "Start board / Washa ubao" }).click();
  await expect(page.getByRole("button", { name: "Start board / Washa ubao" })).toHaveCount(0);
});

test("live: a socket message makes a new call appear, flash, chime and be spoken in English", async ({ page }) => {
  await setup(page, { ws: "accept" });
  await page.goto("/display");
  await expect(page.getByTestId("live-state")).toHaveAttribute("data-state", "live");
  await page.getByRole("button", { name: /Start board/ }).click();
  expect(await spoken(page)).toEqual([]); // what was already on screen is not announced

  await callTicket(page, "A014", "Room 1", "t1");
  const card = cards(page).filter({ hasText: "A014" });
  await expect(card).toHaveAttribute("data-flash", "true");
  await expect.poll(() => spoken(page)).toEqual([{ text: "Ticket A 0 1 4, Room 1", lang: "en-KE" }]);
  expect(await chimes(page)).toBeGreaterThan(0);
  await expect(page.getByTestId("next-up")).not.toContainText("A014");
  await expect(card).not.toHaveAttribute("data-flash", "true", { timeout: 7000 }); // flash ends after 5 s
});

test("Kiswahili announcement follows English when the PC has a Kiswahili voice", async ({ page }) => {
  await setup(page, { ws: "accept", voices: ["en-GB", "sw-KE"] });
  await page.goto("/display");
  await page.getByRole("button", { name: /Start board/ }).click();
  await expect(page.getByTestId("live-state")).toHaveAttribute("data-state", "live");
  await callTicket(page, "D007", "Room 3", "t1");
  await expect.poll(() => spoken(page)).toEqual([
    { text: "Ticket D 0 0 7, Room 3", lang: "en-KE" },
    { text: "Tiketi D 0 0 7, chumba namba 3", lang: "sw-KE" },
  ]);
});

test("a recall is announced again", async ({ page }) => {
  await setup(page, { ws: "accept" });
  await page.goto("/display");
  await page.getByRole("button", { name: /Start board/ }).click();
  await expect(page.getByTestId("live-state")).toHaveAttribute("data-state", "live");
  await callTicket(page, "A014", "Room 1", "t1");
  await expect.poll(async () => (await spoken(page)).length).toBe(1);
  board.now_serving = board.now_serving.map((n) => (n.code === "A014" ? { ...n, called_at: "t2" } : n));
  notify();
  await expect.poll(async () => (await spoken(page)).length).toBe(2);
});

test("silent until someone presses Start (browsers block sound before a click)", async ({ page }) => {
  await setup(page, { ws: "accept" });
  await page.goto("/display");
  await expect(page.getByTestId("live-state")).toHaveAttribute("data-state", "live");
  await callTicket(page, "A014", "Room 1", "t1");
  await page.waitForTimeout(1200);
  expect(await spoken(page)).toEqual([]);
  expect(await chimes(page)).toBe(0);
});

test("names never reach the board, even if the API sends one by mistake", async ({ page }) => {
  await setup(page, { ws: "accept" });
  board.now_serving.push({ code: "Wanjiru Kamau", counter: "Room 1" });
  board.next_up.push("Kiprono");
  await page.goto("/display");
  await expect(cards(page)).toHaveCount(1);
  const text = await page.locator("body").innerText();
  expect(text).not.toContain("Wanjiru");
  expect(text).not.toContain("Kiprono");
});

test("socket down: falls back to polling every 3 s and still updates", async ({ page }) => {
  await setup(page, { ws: "refuse" });
  await page.goto("/display");
  await expect(page.getByTestId("live-state")).toHaveAttribute("data-state", "polling", { timeout: 15_000 });
  board.now_serving.push({ code: "H001", counter: "Room 4", called_at: "t1" }); // no socket message
  await expect(cards(page).filter({ hasText: "H001" })).toBeVisible({ timeout: 5000 });
});
