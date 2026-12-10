import { expect, test, type Page } from "@playwright/test";
const HOST_ONLY_NOTE = "Open Fyodor from its launcher on the host computer to use host tools."; // (services/hostSession.ts)
import { newPlayer } from "./helpers";

const h1Left = async (page: Page, hash: string) => {
  await page.goto(`/${hash}`);
  const h1 = page.locator(".page .page-head h1");
  await expect(h1).toBeVisible();
  return (await h1.boundingBox())!.x;
};

/** A keyword Fyodor understands: Enters, then Mill cards. */
async function teachMill(page: Page, name: string) {
  await page.goto("/#/teach");
  await page.getByTestId("teach-name").fill(name);
  await page.getByRole("button", { name: "Enters", exact: true }).click();
  await page.locator("#t-cat-do").click(); // (one category open at a time)
  await page.getByRole("button", { name: "Mill cards", exact: true }).click();
  await expect(page.getByTestId("teach-verdict")).toHaveText(/Fyodor understands/, { timeout: 20_000 });
}

test("Teach Fyodor is a top-level page: no back arrow, its title where the Cards title is", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 });
  const cards = await h1Left(page, "#/cards");
  await expect(page.locator(".card-browser .page-head .page-sub")).toContainText("Every card Fyodor knows");
  const teach = await h1Left(page, "#/teach");
  expect(teach).toBe(cards);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Teach Fyodor");
  await expect(page.locator(".teach-page .t-back")).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Back to Cards" })).toHaveCount(0);
});

test("Try it opens a table marked as come from Teach Fyodor", async ({ page }) => {
  await teachMill(page, "Plunge");
  await page.getByTestId("teach-try").click();
  await page.waitForURL(/#\/game\/[^?]+\?from=teach$/, { timeout: 30_000 });
});

test("forgetting a taught keyword asks in the app's own dialog", async ({ page }) => {
  let native = false;
  page.on("dialog", (d) => { native = true; void d.dismiss(); });
  await teachMill(page, "Wade");
  await page.getByTestId("teach-save").click();
  const row = page.locator(".t-rows li", { hasText: "Wade" });
  await expect(row).toHaveCount(1);
  await row.getByRole("button", { name: "Delete" }).click();
  await expect(page.getByTestId("confirm-body")).toHaveText("Games in progress keep it.");
  await page.getByTestId("confirm-yes").click();
  await expect(row).toHaveCount(0);
  expect(native).toBe(false);
});

test("Cards keeps the search in the address: Back closes an open card, a reload keeps the search", async ({ page }) => {
  await page.goto("/#/decks");
  await page.goto("/#/cards");
  const search = page.getByPlaceholder("Search cards…");
  await search.fill("forest");
  await expect(page).toHaveURL(/#\/cards\?q=forest$/);
  await page.locator(".grid-card").first().click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await expect(page).toHaveURL(/#\/cards\?q=forest&card=/);
  await page.goBack();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page).toHaveURL(/#\/cards\?q=forest$/);
  await expect(search).toHaveValue("forest");
  await page.locator(".grid-card").first().click(); // Close goes back too: no dead step left behind
  await page.getByRole("dialog").getByRole("button", { name: "Close" }).click();
  await expect(page).toHaveURL(/#\/cards\?q=forest$/);
  await page.reload();
  await expect(page.getByPlaceholder("Search cards…")).toHaveValue("forest");
  await expect(page.locator(".cb-count")).toContainText("for “forest”");
  await page.goBack();
  await expect(page).toHaveURL(/#\/decks$/);
});

const pieces = (page: Page) => page.locator(".t-work [data-row]");

test("the ability you are building survives Try it, a kind switch, and only Start another clears it", async ({ page }) => {
  await teachMill(page, "Glimmerdive");
  await page.getByTestId("teach-try").click();
  await page.waitForURL(/#\/game\/[^?]+\?from=teach$/, { timeout: 30_000 });
  await page.getByRole("link", { name: "Back to Teach Fyodor" }).click();
  await expect(page.getByTestId("teach-name")).toHaveValue("Glimmerdive");
  await expect(pieces(page)).toHaveCount(2);
  await page.getByTestId("teach-kind-action").click();
  await page.getByRole("button", { name: "A keyword", exact: true }).click();
  await expect(page.getByTestId("teach-name")).toHaveValue("Glimmerdive");
  await expect(pieces(page)).toHaveCount(2);
  await expect(page.getByTestId("teach-verdict")).toHaveText(/Fyodor understands/, { timeout: 20_000 });
  await page.getByTestId("teach-save").click();
  await page.getByRole("button", { name: "Start another" }).click();
  await page.reload();
  await expect(page.getByTestId("teach-name")).toHaveValue("");
  await expect(pieces(page)).toHaveCount(0);
});

test("Teach's guidance fits the mode and never shows a field name", async ({ page }) => {
  await page.goto("/#/teach");
  await page.locator("#t-cat-do").click(); // (one category open at a time)
  await page.getByRole("button", { name: "Draw cards", exact: true }).click({ force: true }); // (aria-disabled: nowhere to put it yet)
  await expect(page.locator(".toast")).toContainText("Start with a When piece");
  await page.getByTestId("teach-kind-action").click();
  await expect(page.locator(".t-read .t-hint")).not.toContainText("When piece");
  await page.getByRole("button", { name: "A keyword", exact: true }).click();
  await page.getByTestId("teach-name").fill("Surge");
  await page.locator("#t-cat-when").click();
  await page.getByRole("button", { name: "Enters", exact: true }).click();
  await page.locator("#t-cat-do").click();
  await page.getByRole("button", { name: "Mill cards", exact: true }).click();
  await expect(page.getByTestId("teach-verdict")).toHaveText(/already knows/, { timeout: 20_000 });
  await expect(page.getByTestId("teach-verdict")).not.toHaveText(/^name:/);
});

test("Escape closes a number chip's editor even at its minimum", async ({ page }) => {
  await page.goto("/#/teach");
  await page.getByRole("button", { name: "Enters", exact: true }).click();
  await page.locator("#t-cat-do").click(); // (one category open at a time)
  await page.getByRole("button", { name: "Draw cards", exact: true }).click();
  await pieces(page).filter({ hasText: /draw/i }).locator(".t-chip").first().click();
  await expect(page.locator(".t-pop")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.locator(".t-pop")).toHaveCount(0);
});

test("a card line that names an action offers to teach it once", async ({ page }) => {
  await page.route(/\/api\/teach\/card\//, (route) => route.fulfill({ json: {
    card: { id: "x", name: "Diving Tester", oracle_id: "o", type_line: "Creature", has_script: false }, level: "PARTIAL", level_taught: "PARTIAL",
    lines: [{ text: "When this creature enters, it dives.", face: "Diving Tester", type_line: "Creature", manual: true, taught_id: null, keyword: null,
      action: { name: "dive", param: false } }],
  } }));
  await page.goto("/#/teach");
  await page.getByRole("button", { name: "One card's line" }).click();
  await page.getByPlaceholder("Find the card…").fill("Opt");
  await page.locator(".t-cardpick .search-results li").first().click();
  await expect(page.locator(".t-cardlines li")).toHaveCount(1);
  await expect(page.getByRole("button", { name: /as an action/ })).toHaveCount(1);
});

test("a guest is told up front that only the host can teach", async ({ browser }) => {
  const guest = await newPlayer(browser, true);
  const page = guest.page;
  await page.goto("/#/teach");
  await expect(page.getByTestId("teach-save")).toBeDisabled();
  await expect(page.getByTestId("teach-host-only")).toHaveText(HOST_ONLY_NOTE);
  await expect(page.getByTestId("teach-try")).toHaveAttribute("title", HOST_ONLY_NOTE);
  await guest.context.close();
});

test("Teach follows the house rules: no tracked capitals, one button family, the brass switch, no hover lift", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 });
  await teachMill(page, "Brine");
  await expect(page.getByTestId("teach-save")).toHaveClass(/\btt-btn\b.*\bbrass\b|\bbrass\b.*\btt-btn\b/);
  const caps = await page.locator(".teach-page *").evaluateAll((els) => els.filter((e) => getComputedStyle(e).textTransform === "uppercase").length);
  expect(caps).toBe(0);
  await page.getByTestId("teach-save").click();
  const row = page.locator(".t-rows li", { hasText: "Brine" });
  await expect(row.locator(".st-switch input[role=switch]")).toHaveCount(1);
  await expect(row.locator(".btn")).toHaveCount(0);
  const pill = page.locator(".t-palette .t-pill").first();
  await pill.hover();
  await expect(pill).toHaveCSS("transform", "none");
});

test("the Commands palette opens one category at a time and fits the window", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.goto("/#/teach");
  const open = page.locator(".t-cathead[aria-expanded=true]");
  await expect(open).toHaveCount(1);
  await expect(open).toHaveId("t-cat-when");
  await page.locator("#t-cat-do").click();
  await expect(open).toHaveCount(1);
  await expect(open).toHaveId("t-cat-do");
  // stuck under the 52px top bar at 12px, the whole column is on screen
  const height = await page.locator(".t-palette").evaluate((el) => el.getBoundingClientRect().height);
  expect(height).toBeLessThanOrEqual(768 - 52 - 24);
});

test("Teach's category heads are readable and its headings are sentence case", async ({ page }) => {
  await page.goto("/#/teach");
  await expect(page.locator(".t-cathead").first()).toBeVisible();
  const ratios = await page.locator(".t-cathead").evaluateAll((els) => {
    const rgb = (s: string) => {
      const m = s.match(/color\(srgb ([\d.]+) ([\d.]+) ([\d.]+)/);
      return m ? [m[1], m[2], m[3]].map((v) => Number(v) * 255) : (s.match(/[\d.]+/g) ?? []).slice(0, 3).map(Number);
    };
    const lum = (c: number[]) => {
      const [r, g, b] = c.map((v) => { const x = v / 255; return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; });
      return 0.2126 * r! + 0.7152 * g! + 0.0722 * b!;
    };
    return els.map((el) => {
      const cs = getComputedStyle(el);
      const stops = cs.backgroundImage.match(/(?:rgba?|color)\([^)]*\)/g)!.map(rgb);
      const mid = stops[0]!.map((v, i) => (v + stops[stops.length - 1]![i]!) / 2);
      const [a, b] = [lum(rgb(cs.color)), lum(mid)].sort((x, y) => y - x);
      return { id: el.id, ratio: (a! + 0.05) / (b! + 0.05) };
    });
  });
  expect(ratios.length).toBeGreaterThan(5);
  for (const r of ratios) expect(r.ratio, r.id).toBeGreaterThanOrEqual(4.5);
  await expect(page.locator(".t-read h2")).toHaveCSS("text-transform", "none");
});
