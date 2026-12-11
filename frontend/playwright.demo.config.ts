import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

/**
 * Demo recording, not a test suite: `npm run demo` (or `make web-demo`) drives one French
 * conversation against the backend in demo mode (same servers as the E2E tests) and saves the
 * video to demo-output/invesit-demo.webm.
 */

const SIZE = { width: 1280, height: 800 };

export default defineConfig({
  ...base,
  testDir: "./demo",
  outputDir: "./demo-output/runs",
  timeout: 240_000,
  retries: 0,
  reporter: "list",
  use: {
    ...base.use,
    viewport: SIZE,
    video: { mode: "on", size: SIZE },
    launchOptions: { slowMo: 40 },
  },
  projects: [{ name: "demo" }],
});
