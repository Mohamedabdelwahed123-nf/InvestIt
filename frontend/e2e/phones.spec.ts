import { expect, test, type Page } from "@playwright/test";

/** Every page on small and large phones, upright and sideways (iPhone WebKit, Android Chrome). */

const SIZES = [
  { width: 320, height: 568 },
  { width: 375, height: 667 },
  { width: 430, height: 932 },
  { width: 844, height: 390 },
];
const PAGES = [
  { path: "/", ready: "Total versé" },
  { path: "/prix", ready: "Dans l'actualité" },
  { path: "/bourse", ready: "Votre portefeuille fictif" },
  { path: "/confidentialite", ready: "Confidentialité" },
];
const MIN_TARGET_PX = 44;
const MIN_INPUT_FONT_PX = 16;

/** Whatever sticks out of the screen, is too small for a finger, or makes an iPhone zoom. */
async function problems(page: Page, width: number) {
  return page.evaluate(
    ({ width, minTarget, minFont }) => {
      const label = (e: Element) => `${e.tagName} ${(e.textContent || e.id).trim().slice(0, 40)}`;
      const isShown = (e: Element) => e.getBoundingClientRect().width > 1;
      const scrolls = (e: Element) => {
        for (let p = e.parentElement; p; p = p.parentElement) {
          if (/auto|scroll/.test(getComputedStyle(p).overflowX)) return true;
        }
        return false;
      };
      const wide = [...document.querySelectorAll("body *")].filter(
        (e) =>
          !e.closest("[aria-hidden], svg") &&
          e.getBoundingClientRect().right > width + 1 &&
          !scrolls(e),
      );
      const small = [...document.querySelectorAll("button, a, input, select, textarea, summary")]
        .filter((e) => isShown(e) && !e.closest("p, li[data-kind], h4, [class*=headlines]"))
        .filter((e) => {
          const box = (e.closest("label") ?? e).getBoundingClientRect();
          return box.height < minTarget - 0.5 || box.width < minTarget - 0.5;
        });
      const zooms = [...document.querySelectorAll("input, select, textarea")].filter(
        (e) => parseFloat(getComputedStyle(e).fontSize) < minFont,
      );
      return {
        wide: wide.map(label),
        small: small.map(label),
        zooms: zooms.filter((e) => !e.matches("[type=radio], [type=checkbox]")).map(label),
      };
    },
    { width, minTarget: MIN_TARGET_PX, minFont: MIN_INPUT_FONT_PX },
  );
}

const NONE = { wide: [], small: [], zooms: [] };

test.beforeEach(({ isMobile }) => {
  test.skip(!isMobile, "phones only");
});

for (const { path, ready } of PAGES) {
  test(`${path} fits every phone and every finger`, async ({ page }) => {
    await page.goto(path);
    await expect(page.getByText(ready).first()).toBeVisible();
    for (const size of SIZES) {
      await page.setViewportSize(size);
      await expect
        .poll(() => problems(page, size.width), { message: `${size.width}px`, timeout: 5_000 })
        .toEqual(NONE);
    }
  });
}

test("the plans and the exchange fit a phone after the conversation", async ({ page }) => {
  await page.goto("/");
  for (const answer of ["J'ai 1000 TND", "12 mois", "oui", "un peu inquiet"]) {
    const box = page.getByRole("textbox");
    await expect(box).toBeEnabled();
    await box.fill(answer);
    await page.getByRole("button", { name: "Envoyer" }).click();
  }
  const exchange = page.getByRole("article", { name: "Bourse de Tunis" });
  await expect(exchange).toContainText("Pire période");
  await expect(exchange).toContainText("ont fini en dessous");

  // The keyboard must not come back over the answer: a button leads to the plans.
  await expect(page.getByRole("textbox")).not.toBeFocused();
  await page.getByRole("link", { name: /Voir vos deux plans/ }).click();
  await expect(page.getByRole("heading", { name: "Vos deux plans" })).toBeInViewport();

  for (const size of SIZES) {
    await page.setViewportSize(size);
    await expect
      .poll(() => problems(page, size.width), { message: `${size.width}px`, timeout: 5_000 })
      .toEqual(NONE);
  }
});

test("the drawn index stops for a reader who asked for less motion", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  const backdrop = page.getByTestId("index-backdrop");
  await expect(backdrop).toBeAttached();
  const running = await backdrop.evaluate((e) => e.getAnimations({ subtree: true }).length);
  expect(running).toBe(0);
});
