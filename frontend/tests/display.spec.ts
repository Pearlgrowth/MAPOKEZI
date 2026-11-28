// The waiting-room TV must show ticket codes only, never names (CLAUDE.md rule).
import { expect, test } from "@playwright/test";
import requests from "../src/api/mocks/requests.json" with { type: "json" };

test("display board shows codes, no staff nav, no patient names", async ({ page }) => {
  await page.goto("/display");
  await expect(page.getByText(/^[A-Z]\d{3}$/).first()).toBeVisible();
  await expect(page.getByRole("navigation")).toHaveCount(0);
  const text = await page.locator("body").innerText();
  for (const r of requests) {
    const name = (r as { parsed?: { patient_name?: string | null } }).parsed?.patient_name;
    if (name) expect(text).not.toContain(name);
  }
});
