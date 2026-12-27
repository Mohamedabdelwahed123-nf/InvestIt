import { expect, test } from "@playwright/test";

/** Runs on the made-up SAMPLE prices written by `backend.market.demo` (never the real data). */

test("a reader sees the season and the news, votes and suggests a product", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Prix du quotidien" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Prix du quotidien" })).toBeVisible();
  await expect(page.getByText(/ces prix et ces titres sont fictifs/)).toBeVisible();
  await expect(page.getByRole("region", { name: /montent souvent/ })).toContainText("Tomates");

  const news = page.getByRole("region", { name: "Dans l'actualité" });
  await news.getByRole("button", { name: /Pénuries/ }).click();
  await expect(news.getByRole("link")).toHaveCount(1);

  await page.getByRole("searchbox").fill("tomate");
  const votes = page.getByRole("group", { name: /: Tomates$/ });
  await votes.getByRole("button", { name: /Hausse/ }).click();
  await expect(votes.getByRole("button", { name: /Hausse/ })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await page.reload();
  await expect(votes.getByRole("button", { name: /Hausse/ })).toHaveAttribute(
    "aria-pressed",
    "true",
  );

  await page.getByLabel("Nom du produit").fill("Miel");
  await page.getByRole("button", { name: "Proposer" }).click();
  await expect(page.getByText(/votre proposition est enregistrée/)).toBeVisible();

  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBe(0);
});

test("the chat answers a price question with its articles", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Quels produits vont augmenter ?" }).click();
  const answer = page.locator("li[data-kind='answer']");
  await expect(answer).toContainText("Tomates");
  await expect(answer.getByRole("link").first()).toHaveAttribute("href", /^https:\/\//);
  await expect(page.getByRole("heading", { name: "Vos deux plans" })).toHaveCount(0);
});
