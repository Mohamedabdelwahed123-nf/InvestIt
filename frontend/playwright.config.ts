import { tmpdir } from "node:os";
import { join } from "node:path";

import { defineConfig, devices } from "@playwright/test";

/**
 * End-to-end: the real website against the real backend in demo mode (no Docker, no API key:
 * in-memory checkpointer, SAMPLE data, offline keyword reader instead of an LLM).
 */

const API_PORT = 8010;
const WEB_PORT = 3100;
const WEB_URL = `http://localhost:${WEB_PORT}`;
/** Made-up SAMPLE prices, so a test vote never reaches the real price data. */
const MARKET_DB = join(tmpdir(), "invesit-e2e-market.db");
const BOURSE_DB = join(tmpdir(), "invesit-e2e-bourse.db");
const isCI = !!process.env.CI;

export default defineConfig({
  testDir: "./e2e",
  timeout: 90_000,
  expect: { timeout: 30_000 },
  // Each savings conversation starts calculator processes: more at once overloads a laptop.
  workers: 2,
  retries: isCI ? 1 : 0,
  reporter: isCI ? [["github"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: WEB_URL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "mobile", use: { ...devices["Pixel 7"] } },
    { name: "iphone", use: { ...devices["iPhone 13"] } },
  ],
  webServer: [
    {
      command:
        `uv run python -m backend.market.demo --db "${MARKET_DB}" && ` +
        `uv run python -m backend.bourse.demo --db "${BOURSE_DB}" && ` +
        `uv run uvicorn backend.api.main:app --port ${API_PORT}`,
      cwd: "..",
      url: `http://127.0.0.1:${API_PORT}/health`,
      reuseExistingServer: !isCI,
      timeout: 120_000,
      env: {
        CHECKPOINTER: "memory",
        API_DATA: "sample",
        MARKET_DB,
        BOURSE_DB,
        LLM_PROVIDER: "fake",
        CORS_ORIGINS: JSON.stringify([WEB_URL]),
        RATE_LIMIT_PER_MINUTE: "600",
      },
    },
    {
      // The built site, as visitors get it: the dev server re-runs effects and cancels messages.
      command: `npm run build && npm run start -- --port ${WEB_PORT}`,
      url: WEB_URL,
      reuseExistingServer: !isCI,
      timeout: 180_000,
      env: { NEXT_PUBLIC_API_URL: `http://127.0.0.1:${API_PORT}` },
    },
  ],
});
