import { expect, test } from "@playwright/test";
import { hostLobby, hostTable } from "./helpers";

const NAMES = ["Play", "Decks", "Cards", "Pod stats", "Teach Fyodor", "Assets", "Settings"];
const PAGES = ["play", "decks", "cards", "stats", "teach", "assets", "settings"];
const links = (page: import("@playwright/test").Page) => page.locator(".topnav a:not(.brand)");

test("the top bar: seven links in two groups, the current one marked, the tab named after the page", async ({ page }) => {
  await page.goto("/#/cards");
  await expect(links(page)).toHaveText(NAMES);
  await expect(page.locator(".topnav > *").nth(5)).toHaveClass("spacer"); // brand, four main links, then the gap before the tools
  await expect(page.getByRole("link", { name: "Assets" })).toHaveAttribute("title", "Sleeves, playmats and table images");
  await expect(page).toHaveTitle("Cards · Fyodor");
  await expect(page.locator('.topnav a[aria-current="page"]')).toHaveText(["Cards"]);
  await page.locator(".topnav").getByRole("link", { name: "Teach Fyodor" }).click();
  await expect(page).toHaveURL(/#\/teach$/);
  await expect(page.locator('.topnav a[aria-current="page"]')).toHaveText(["Teach Fyodor"]);
  await expect(page.locator(".topnav a.active")).toHaveText(["Teach Fyodor"]);
  await expect(page).toHaveTitle("Teach Fyodor · Fyodor");
  await page.locator(".topnav").getByRole("link", { name: "Pod stats" }).click();
  await expect(page).toHaveTitle("Pod stats · Fyodor");
  await page.locator(".topnav .brand").click();
  await expect(page).toHaveTitle("Fyodor");
});

test("the top bar's links are in the body face; only the wordmark is engraved", async ({ page }) => {
  await page.goto("/#/decks");
  const font = (sel: string) => page.locator(sel).evaluate((e) => getComputedStyle(e).fontFamily);
  expect(await font('.topnav a[aria-current="page"]')).toMatch(/^"?Inter/);
  expect(await font(".topnav .brand")).toMatch(/^"?Cinzel/);
});

test("nothing in the top bar wraps or touches at 1366", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.goto("/#/play");
  const boxes = await page.locator(".topnav > a").evaluateAll((els) => els.map((el) => {
    const r = el.getBoundingClientRect();
    return { left: r.left, right: r.right, height: r.height, lines: el.getClientRects().length };
  }));
  for (const [i, b] of boxes.entries()) {
    expect(b.lines).toBe(1);
    if (i) expect(b.left).toBeGreaterThan(boxes[i - 1]!.right);
  }
  expect(boxes.at(-1)!.right).toBeLessThanOrEqual(1366);
  expect(new Set(boxes.slice(1).map((b) => b.height)).size).toBe(1); // one line each
});

test("Skip to content is the first Tab stop on every shell page and takes focus into main", async ({ page }) => {
  for (const section of PAGES) {
    await page.goto(`/#/${section}`);
    await expect(page.locator(".page h1").first()).toBeVisible();
    // the keyboard starts from the top of the document, as on a fresh load (Decks and Cards put focus in their search field)
    await page.evaluate(() => {
      const start = document.body.insertBefore(document.createElement("i"), document.body.firstChild);
      start.tabIndex = -1;
      start.focus();
      start.remove();
    });
    await page.keyboard.press("Tab");
    const skip = page.getByRole("button", { name: "Skip to content" });
    await expect(skip, section).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(page.locator("main"), section).toBeFocused();
  }
});

test("a page change puts focus in main unless the page placed it itself", async ({ page }) => {
  await page.goto("/#/stats");
  await page.locator(".topnav").getByRole("link", { name: "Settings" }).focus();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/#\/settings$/);
  await expect(page.locator("main")).toBeFocused();
  await page.locator(".topnav").getByRole("link", { name: "Cards" }).click();
  await expect(page.getByPlaceholder("Search cards…")).toBeFocused(); // (Cards focuses its search field: the page wins)
});

test("Home, the lobby and the table draw no skip button", async ({ page }) => {
  await page.goto("/#/");
  await expect(page.locator(".home-col")).toBeVisible();
  await expect(page.locator(".skip-link")).toHaveCount(0);
  await hostLobby(page, { name: "Skip check" });
  await expect(page.locator(".skip-link")).toHaveCount(0);
  await hostTable(page, { players: 1, mulligan: "none" });
  await expect(page.locator(".skip-link")).toHaveCount(0);
});

test("an unknown address goes Home instead of drawing the launcher under the top bar", async ({ page }) => {
  await page.goto("/#/nonsense");
  await expect(page).toHaveURL(/\/#\/$/);
  await expect(page.locator(".home-col")).toBeVisible();
  await expect(page.locator(".topnav")).toHaveCount(0);
  await expect(page).toHaveTitle("Fyodor");
});
