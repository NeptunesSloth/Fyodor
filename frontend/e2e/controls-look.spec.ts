import { expect, test, type Page } from "@playwright/test";
import { saveDecks } from "./helpers";

/**
 * One look for the shared controls on every page: the lead button, the plain button, the selected segment, the select with its
 * brass chevron, honest disabled buttons (no see-through brass), brass sliders and checkboxes, opaque card suggestions and the
 * seat buttons' names in the styled tooltip.
 */
test.use({ viewport: { width: 1920, height: 1080 } });
test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("fyodor.welcomeDone", "1");
    localStorage.setItem("fyodor.tips.seen", JSON.stringify(["off"]));
    localStorage.setItem("fyodor.renderer", "2d");
  });
});

/** Puts `html` on the page and returns each child's computed style (the shared rules in styles.css, whatever page carries them). */
function probe(page: Page, html: string) {
  return page.evaluate((h) => {
    const box = document.createElement("div");
    box.innerHTML = h;
    document.body.appendChild(box);
    const out = [...box.children].map((el) => {
      const s = getComputedStyle(el);
      return { font: s.fontFamily, size: s.fontSize, height: el.getBoundingClientRect().height, opacity: s.opacity, image: s.backgroundImage, color: s.color, accent: s.accentColor };
    });
    box.remove();
    return out;
  }, html);
}

test("shared buttons: the lead action, the plain button and honest disabled states", async ({ page }) => {
  await page.goto("/#/settings");
  await expect(page.locator(".app")).toBeVisible();
  const [lead, plain, primary, primaryOff, ttOff] = await probe(page,
    `<button class="tt-btn lead">Lead</button><button class="btn">Plain</button><button class="btn primary">On</button>` +
    `<button class="btn primary" disabled>Off</button><button class="tt-btn" disabled>Off</button>`);
  expect(lead!.font).toContain("Cinzel");
  expect(lead!.size).toBe("15px");
  expect(lead!.height).toBe(38);
  expect(plain!.size).toBe("13px");
  expect(plain!.height).toBe(30);
  expect(primaryOff!.opacity).toBe("1"); // a dimmed brass button reads as muddy brass: it turns steel instead
  expect(primaryOff!.image).not.toBe(primary!.image);
  expect(ttOff!.opacity).toBe("1");
});

test("the table: selected segment, themed select, disabled Redo, brass slider, seat button names in the tooltip", async ({ page }) => {
  // a hot-seat table (both seats on this computer): the bar carries the View select
  const decks = await saveDecks(page);
  const made = await page.request.post("/api/games", { data: {
    name: "Look", format: "commander", mode: "local", shuffle: false, first_player: 0, mulligan_rule: "none", automation: "full",
    players: decks.map((d, i) => ({ name: ["Alice", "Bob"][i], deck_id: d.id })) } });
  expect(made.ok(), await made.text()).toBeTruthy();
  await page.goto(`/#/game/${((await made.json()) as { game: { id: string } }).game.id}`);
  const intro = page.getByTestId("game-intro");
  if (await intro.isVisible({ timeout: 3000 }).catch(() => false)) await page.keyboard.press("Escape");
  await expect(page.getByTestId("seat-buttons")).toBeVisible();

  const view = page.locator(".seat-switch select").first();
  await expect(view).toBeVisible();
  expect(await view.evaluate((e) => getComputedStyle(e).appearance)).toBe("none");
  expect(await view.evaluate((e) => getComputedStyle(e).backgroundImage)).toContain("url(");

  const redo = page.getByRole("button", { name: "Redo", exact: true });
  await expect(redo).toBeDisabled();
  expect(await redo.evaluate((e) => getComputedStyle(e).opacity)).toBe("1");

  const [on, accent] = await probe(page, `<button class="tt-btn on">On</button><span style="color: var(--accent)"></span>`);
  const [range] = await probe(page, `<input type="range">`);
  expect(range!.accent).toBe(accent!.color);

  await page.getByTestId("auto-level").click();
  const chosen = page.locator('[data-testid="automation-settings"] .segmented button.on').first();
  await expect(chosen).toBeVisible();
  expect(await chosen.evaluate((e) => getComputedStyle(e).backgroundImage)).toBe(on!.image);
  expect(await chosen.evaluate((e) => getComputedStyle(e).color)).toBe(on!.color);
  await page.keyboard.press("Escape");

  await page.getByTestId("seat-btn-extras").focus();
  const tip = page.locator(".sym-tip.on");
  await expect(tip).toBeVisible();
  await expect(tip).toHaveText(/\S/);
  expect(await page.getByTestId("seat-btn-extras").getAttribute("aria-label")).toBe(await tip.textContent());
});

test("deck editor: the section select is themed and the card suggestions are opaque", async ({ page }) => {
  const [deck] = await saveDecks(page);
  await page.goto(`/#/decks/${deck!.id}`);
  const select = page.getByRole("combobox", { name: "Add cards to" });
  await expect(select).toBeVisible();
  expect(await select.evaluate((e) => getComputedStyle(e).appearance)).toBe("none");
  expect(await select.evaluate((e) => getComputedStyle(e).backgroundImage)).toContain("url(");

  await page.locator(".de-add input").first().fill("bolt");
  const list = page.locator(".search-results");
  await expect(list).toBeVisible();
  const bg = await list.evaluate((e) => getComputedStyle(e).backgroundColor);
  expect(bg).toMatch(/^rgb\(/); // rgba(...) would let the deck show through
});
