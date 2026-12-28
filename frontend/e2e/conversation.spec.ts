import { expect, test, type Page } from "@playwright/test";

/** Answers the offline keyword reader understands (backend demo mode, no LLM). */
const ANSWERS = ["I have 1000 TND", "12 months", "yes", "a bit worried"];

async function say(page: Page, text: string) {
  const box = page.getByRole("textbox");
  await expect(box).toBeEnabled();
  await box.fill(text);
  await box.press("Enter");
}

test("a saver gets both plans, the past outcomes and the disclaimer", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Comment ça marche" })).toBeVisible();

  await say(page, ANSWERS[0]);
  // The backend asks the next missing field; the composer is enabled again once it arrives.
  await expect(page.locator("ol li[data-kind='question']")).toHaveCount(2);

  for (const answer of ANSWERS.slice(1)) {
    await say(page, answer);
  }

  await expect(page.getByRole("heading", { name: "Vos deux plans" })).toBeVisible();
  await expect(page.getByRole("article", { name: "Prudent" })).toBeVisible();
  await expect(page.getByRole("article", { name: "Croissance" })).toBeVisible();
  await expect(page.getByText("Données d'exemple")).toBeVisible();

  const table = page.getByRole("table");
  await expect(table.locator("tbody tr")).toHaveCount(2);
  await expect(table).toContainText("TND");

  const disclaimer = page.getByTestId("disclaimer");
  await expect(disclaimer).toContainText("not advice");

  // Kept as a test artifact for visual review (and the README).
  await page.screenshot({ path: test.info().outputPath("results.png"), fullPage: true, scale: "css" });
});

test("the interface switches to English", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "English" }).click();
  await expect(page.getByRole("heading", { name: "How it works" })).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
});
