import { expect, test } from "@playwright/test";

/** Runs on the made-up SAMPLE shares written by `backend.bourse.demo` (never the real data). */

test("a learner places a pretend order and sets an alert", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Bourse", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Bourse de Tunis" })).toBeVisible();
  await expect(page.getByText(/ces entreprises et ces cours sont fictifs/)).toBeVisible();
  await expect(page.getByRole("region", { name: /Tunindex/ })).toContainText("sur un an");

  const quantity = page.getByLabel("Nombre d'actions");
  await quantity.fill("1000000");
  await page.getByRole("button", { name: "Voir le coût" }).click();
  await expect(page.getByText(/Pas assez d'argent fictif/)).toBeVisible();
  await quantity.fill("10");
  await page.getByRole("button", { name: "Voir le coût" }).click();
  await page.getByRole("button", { name: "Confirmer l'ordre" }).click();
  const wallet = page.getByRole("region", { name: "Votre portefeuille fictif" });
  await expect(wallet).toContainText("10 ×");

  await page.getByRole("button", { name: "Descend à" }).click();
  await page.getByLabel("Cours en dinars").fill("0,5");
  await page.getByRole("button", { name: "Créer l'alerte" }).click();
  const alerts = page.getByRole("region", { name: "Vos alertes" });
  await expect(alerts).toContainText("pas encore atteint");

  await page.reload();
  await expect(wallet).toContainText("10 ×");
  await expect(alerts).toContainText("pas encore atteint");

  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBe(0);
});
