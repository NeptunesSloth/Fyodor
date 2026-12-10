import { expect, test, type Page } from "@playwright/test";
import { hostLobby, saveDecks } from "./helpers";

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

/** The computed look that decides "the same button": face, size, height; and the selected look of a segment. */
const lookOf = (page: Page, sel: string) => page.locator(sel).first().evaluate((e) => {
  const s = getComputedStyle(e);
  return { font: s.fontFamily, size: s.fontSize, height: e.getBoundingClientRect().height, image: s.backgroundImage, color: s.color };
});
const expectLead = async (page: Page, sel: string) => {
  await expect(page.locator(sel).first()).toBeVisible();
  const l = await lookOf(page, sel);
  expect(l.font, sel).toContain("Cinzel");
  expect(l.size, sel).toBe("15px");
  expect(l.height, sel).toBe(38);
};

test("page skins: one lead button, one empty-state title, one selected look on every page", async ({ page }) => {
  // the empty shelves, whatever other specs left on this server
  await page.route("**/api/decks", (r) => r.request().method() === "GET" ? r.fulfill({ json: [] }) : r.continue());
  await page.route("**/api/pod/players", (r) => r.fulfill({ json: [] }));
  await page.route("**/api/pod/results**", (r) => r.fulfill({ json: [] }));
  await page.goto("/#/decks");
  await expectLead(page, ".dk-empty-text .tt-btn.brass");
  const decksTitle = (await lookOf(page, ".dk-empty-text h2")).size;
  await page.goto("/#/stats");
  await expectLead(page, ".ps-empty-go");
  expect((await lookOf(page, ".ps-empty h2")).size).toBe(decksTitle);
  await page.unrouteAll();

  const [deck] = await saveDecks(page);
  await page.goto("/#/decks");
  await expectLead(page, ".dk-import");
  await page.goto(`/#/decks/${deck!.id}`);
  await expectLead(page, ".de-play");

  await page.goto("/#/settings");
  const backup = page.getByRole("button", { name: "Back up Fyodor now" });
  await expect(backup).toBeVisible();
  expect(await backup.evaluate((e) => getComputedStyle(e).fontFamily)).not.toContain("Cinzel"); // the page's lead is not a backup

  // the selected segment is the .tt-btn.on steel on Cards, Play and the lobby
  const [on] = await probe(page, `<button class="tt-btn on">On</button>`);
  const sameAsOn = async (sel: string) => {
    await expect(page.locator(sel).first()).toBeVisible();
    const l = await lookOf(page, sel);
    expect(l.image, sel).toBe(on!.image);
    expect(l.color, sel).toBe(on!.color);
  };
  await page.goto("/#/cards");
  await sameAsOn(".cb-seg button.on");
  await page.goto("/#/play");
  await sameAsOn(".pg-segs label.on");
  await hostLobby(page, { name: "Look" });
  await sameAsOn(".nx-segs button.on");

  // Table settings sit on the same steel as every dialog: no walnut rim
  await page.getByRole("button", { name: "Table settings" }).click();
  const modal = page.locator(".modal:has(.lobby-settings)");
  await expect(modal).toBeVisible();
  expect(await modal.evaluate((e) => getComputedStyle(e).boxShadow)).not.toContain("0px 0px 0px 6px");
});
