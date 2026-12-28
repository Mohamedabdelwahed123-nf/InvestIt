import { expect, test } from "@playwright/test";

/** What every visitor and every browser relies on once the site is public. */

test("pages are served with their security headers and break no rule of their own", async ({
  page,
}) => {
  const refused: string[] = [];
  page.on("console", (message) => {
    if (/content security policy|refused to/i.test(message.text())) refused.push(message.text());
  });
  for (const path of ["/", "/prix", "/bourse", "/confidentialite"]) {
    const response = await page.goto(path);
    const headers = response?.headers() ?? {};
    expect(headers["content-security-policy"]).toContain("frame-ancestors 'none'");
    expect(headers["x-content-type-options"]).toBe("nosniff");
    expect(headers["x-powered-by"]).toBeUndefined();
    await expect(page.locator("h1, h2").first()).toBeVisible();
  }
  expect(refused).toEqual([]);
});

test("a wrong address gets a real 404 and a way back", async ({ page }) => {
  const response = await page.goto("/rien");
  expect(response?.status()).toBe(404);
  await page.getByRole("link", { name: "Retour à l'accueil" }).click();
  await expect(page).toHaveURL("/");
});

test("the privacy page opens from the bottom of the page", async ({ page }) => {
  await page.goto("/prix");
  await page.getByRole("link", { name: "Confidentialité" }).click();
  await expect(page.getByRole("heading", { name: "La conversation" })).toBeVisible();
});
