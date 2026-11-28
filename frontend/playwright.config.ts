import { defineConfig } from "@playwright/test";

// UI tests run against Vite with mocks on (started in tests/global-setup.ts), so no backend is needed.
export default defineConfig({
  testDir: "./tests",
  globalSetup: "./tests/global-setup.ts",
  fullyParallel: true,
  reporter: "list",
  use: { baseURL: "http://localhost:5198", viewport: { width: 1366, height: 768 } },
});
