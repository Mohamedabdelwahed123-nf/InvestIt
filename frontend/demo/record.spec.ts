import path from "node:path";
import { expect, test, type Locator, type Page } from "@playwright/test";

/**
 * Records the demo video (run with `npm run demo`, see playwright.demo.config.ts).
 * French answers the backend's offline keyword reader understands; 2 years fits the SAMPLE
 * history (2023-2025), so the bad / average / good simulation is shown.
 */
const ANSWERS = ["J'ai 5000 DT à placer", "2 ans", "oui", "un peu inquiet"];
const VIDEO_PATH = path.resolve("demo-output", "invesit-demo.webm");
const TYPING_DELAY_MS = 55;
const BEAT_MS = 400;
const PAUSE_MS = 1_800;

async function say(page: Page, text: string): Promise<void> {
  const box = page.getByRole("textbox");
  await expect(box).toBeEnabled();
  await box.click();
  await box.pressSequentially(text, { delay: TYPING_DELAY_MS });
  await page.waitForTimeout(BEAT_MS);
  await box.press("Enter");
}

async function showSlowly(page: Page, target: Locator): Promise<void> {
  await expect(target).toBeVisible();
  await target.evaluate((el) => el.scrollIntoView({ behavior: "smooth", block: "start" }));
  await page.waitForTimeout(PAUSE_MS);
}

test("record the Invesit demo", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Comment ça marche" })).toBeVisible();
  await page.waitForTimeout(PAUSE_MS);

  for (const answer of ANSWERS) {
    await say(page, answer);
  }

  await showSlowly(page, page.getByRole("heading", { name: "Vos deux plans" }));
  await showSlowly(page, page.getByRole("table"));
  await showSlowly(page, page.getByTestId("disclaimer"));
  await page.waitForTimeout(PAUSE_MS);

  // The video is written when the page closes.
  await page.close();
  await page.video()?.saveAs(VIDEO_PATH);
});
