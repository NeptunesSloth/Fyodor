import { expect, test, type Page } from "@playwright/test";
import { saveDecks } from "./helpers";

/** The table's overlays share one steel surface and one corner; menu hints never fall off; the selection bar keeps its close button. */
async function table(page: Page) {
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.addInitScript(() => {
    localStorage.setItem("fyodor.welcomeDone", "1");
    localStorage.setItem("fyodor.tips.seen", JSON.stringify(["off"]));
    localStorage.setItem("fyodor.renderer", "2d");
  });
  const decks = await saveDecks(page);
  const res = await page.request.post("/api/games", { data: { name: "Edges", mode: "local", shuffle: false, mulligan_rule: "none", first_player: 0, automation: "off",
    players: ["Alice", "Bob"].map((name, i) => ({ name, deck_id: decks[i]!.id })) } });
  const gid = ((await res.json()) as { game: { id: string } }).game.id;
  const act = async (action: Record<string, unknown>) => expect((await page.request.post(`/api/games/${gid}/actions`, { data: { action } })).ok()).toBeTruthy();
  await act({ type: "draw", player: "p1", count: 7 });
  const view = (await (await page.request.get(`/api/games/${gid}/view?viewer=p1`)).json()) as { zones: Record<string, string[]> };
  const card = view.zones["p1:hand"]![0]!;
  await act({ type: "move", card_ids: [card], to: { zone: "battlefield", player: "p1" }, x: 40, y: 40 });
  await act({ type: "counter", card_ids: [card], kind: "+1/+1", delta: 2 });
  await act({ type: "counter", card_ids: [card], kind: "a-very-long-counter-name", delta: 1 });
  await page.goto(`/#/game/${gid}`);
  await expect(page.locator(".game-screen")).toBeVisible();
  return { card };
}

const css = (page: Page, sel: string, prop: string) => page.locator(sel).first().evaluate((e, p) => getComputedStyle(e).getPropertyValue(p), prop);

test("the Bag, menus, the log and dialogs share one surface and corner", async ({ page }) => {
  await table(page);
  await page.getByRole("button", { name: "Help" }).click();
  const radius = await css(page, ".modal", "border-radius");
  const surface = await css(page, ".modal", "background-image");
  await page.keyboard.press("Escape");
  await page.getByTestId("seat-btn-extras").click();
  await expect(page.getByTestId("extras-panel")).toBeVisible();
  expect(await css(page, ".extras-panel", "border-radius")).toBe(radius);
  expect(await css(page, ".extras-panel", "background-image")).toBe(surface);
  expect(await css(page, ".extras-title", "font-family")).toContain("Cinzel");
  await page.keyboard.press("Escape");
  await page.locator(".log-pill").click();
  expect(await css(page, ".log-drawer.open", "border-radius")).toBe(radius);
  await page.locator(".log-close").click();
  await page.locator(".player-area.mine .battlefield").click({ button: "right", position: { x: 600, y: 120 } });
  await expect(page.locator(".ctx-menu")).toBeVisible();
  expect(await css(page, ".ctx-menu", "border-radius")).toBe(radius);
  await page.keyboard.press("Escape");
  expect(await css(page, ".t3d-flag", "text-transform")).toBe("none");
});

test("menu hints stay inside the menu; the wrapped selection bar keeps its close button top right", async ({ page }) => {
  const { card } = await table(page);
  await page.locator(".undo-more").click();
  const menu = page.locator(".ctx-menu");
  await expect(menu).toBeVisible();
  const m = (await menu.boundingBox())!;
  for (const h of await menu.locator(".ctx-hint").all()) {
    const b = (await h.boundingBox())!;
    expect(b.x + b.width).toBeLessThanOrEqual(m.x + m.width + 0.5);
  }
  await page.keyboard.press("Escape");
  await page.locator(`.player-area.mine [data-card-id="${card}"]`).click();
  const bar = page.locator(".selection-bar.anchored");
  await expect(bar).toBeVisible();
  const close = (await bar.getByRole("button", { name: "Clear selection" }).boundingBox())!;
  const b = (await bar.boundingBox())!;
  expect(Math.abs(close.y - (b.y + 4))).toBeLessThanOrEqual(1.5);
  expect(Math.abs(close.x + close.width - (b.x + b.width - 4))).toBeLessThanOrEqual(1.5);
});
