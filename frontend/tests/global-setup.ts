// Start two Vite servers for the UI tests and stop them afterwards:
//   5198  mocks on  (most specs: the app runs on in-memory mock data)
//   5197  mocks off (real-API mode: specs fake the backend with page.route / page.routeWebSocket)
// We manage the processes ourselves: Playwright's webServer option hangs on Windows at shutdown,
// and running Vite in-process clashes with Playwright's TypeScript loader.
import { spawn, spawnSync, type ChildProcess } from "node:child_process";

export const MOCK_URL = "http://localhost:5198";
export const API_URL = "http://localhost:5197";

async function waitFor(url: string, timeoutMs = 30_000) {
  const end = Date.now() + timeoutMs;
  while (Date.now() < end) {
    try { if ((await fetch(url)).ok) return; } catch { /* not up yet */ }
    await new Promise((r) => setTimeout(r, 300));
  }
  throw new Error(`Vite did not start on ${url}`);
}

function startVite(port: number, useMocks: boolean): ChildProcess {
  return spawn(process.execPath, ["node_modules/vite/bin/vite.js", "--port", String(port), "--strictPort"], {
    // A variable already in the environment beats frontend/.env, so this wins over VITE_USE_MOCKS=true there.
    env: { ...process.env, VITE_USE_MOCKS: String(useMocks) },
    stdio: "ignore",
  });
}

export default async function globalSetup() {
  const servers = [startVite(5198, true), startVite(5197, false)];
  await Promise.all([waitFor(MOCK_URL), waitFor(API_URL)]);
  return async () => {
    for (const vite of servers) {
      if (process.platform === "win32") spawnSync("taskkill", ["/pid", String(vite.pid), "/T", "/F"], { stdio: "ignore" });
      else vite.kill("SIGTERM");
    }
  };
}
