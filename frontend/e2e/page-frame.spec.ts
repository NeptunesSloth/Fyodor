import { expect, test, type Page } from "@playwright/test";

// measured in the built app, because a page's own rule once won or lost by its place in the bundle
const PAGES = ["#/play", "#/decks", "#/cards", "#/teach", "#/stats", "#/assets", "#/settings"];

const frame = (page: Page) => page.evaluate(() => {
  const el = document.querySelector(".page")!;
  const box = el.getBoundingClientRect();
  const main = getComputedStyle(document.querySelector(".app-main")!); // headless Chromium draws no scrollbar: its room is read from the style
  return {
    left: box.left, width: box.width, gutter: getComputedStyle(el).paddingLeft, title: getComputedStyle(el.querySelector("h1")!).fontSize,
    barRoom: main.scrollbarGutter, bar: main.scrollbarWidth,
  };
});

for (const [width, height] of [[1440, 900], [1920, 1080]] as const) {
  test(`one page frame and one title size on every page at ${width}`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    const seen: Record<string, Awaited<ReturnType<typeof frame>>> = {};
    for (const hash of PAGES) {
      await page.goto(`/${hash}`);
      await expect(page.locator(".page h1").first()).toBeVisible();
      seen[hash] = await frame(page);
    }
    for (const hash of PAGES) expect(seen[hash], hash).toEqual({ ...seen["#/play"], title: "28px", barRoom: "stable" });
  });
}

test("keyboard focus is brass in the top bar and on Cards, not the table's ice", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/#/cards");
  await expect(page.locator(".page h1")).toBeVisible();
  const [brass, ice] = await page.evaluate(() => ["--accent-2", "--select"].map((token) => {
    const probe = document.body.appendChild(document.createElement("i"));
    probe.style.color = `var(${token})`;
    const color = getComputedStyle(probe).color;
    probe.remove();
    return color;
  }));
  expect(brass).not.toBe(ice);
  const ring = () => page.evaluate(() => {
    const el = document.activeElement!;
    const s = getComputedStyle(el);
    return { link: el.matches("a"), onPage: !!el.closest(".page"), ring: `${s.outlineStyle} ${s.outlineWidth} ${s.outlineColor}` };
  });
  await expect(page.getByPlaceholder("Search cards…")).toBeFocused(); // (it takes focus on arrival: the page's first link is one stop back)
  await page.keyboard.press("Shift+Tab");
  expect(await ring()).toEqual({ link: true, onPage: true, ring: `solid 2px ${brass}` });
  await page.keyboard.press("Shift+Tab");
  expect(await ring()).toEqual({ link: true, onPage: false, ring: `solid 2px ${brass}` }); // the top bar's last link
});
