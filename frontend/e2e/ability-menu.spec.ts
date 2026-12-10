import { expect, test } from "@playwright/test";
import { menuPath, saveDecks } from "./helpers";

/**
 * The card menu's activated abilities: cost in symbols, the whole effect, a reason when greyed out, keys 1–9.
 * And its submenus: one opened from a submenu is drawn whole, beside its row.
 */
const OUT = process.env.SHOT_DIR ?? "";

test("card menu shows activated abilities as cost + whole effect, and key 1 activates the first", async ({ page }) => {
  test.setTimeout(120_000);
  await page.setViewportSize({ width: 1600, height: 900 });
  await page.addInitScript(() => localStorage.setItem("fyodor.welcomeDone", "1"));
  const decks = await saveDecks(page);
  const res = await page.request.post("/api/games", { data: { name: "Menu", mode: "local", automation: "full", shuffle: false, first_player: 0,
    mulligan_rule: "none", players: [{ name: "Alice", deck_id: decks[0]!.id }, { name: "Bob", deck_id: decks[1]!.id }] } });
  const gameId = ((await res.json()) as { game: { id: string } }).game.id;
  type V = { turn: { phase: string }; cards: Record<string, { name: string }> };
  const view = async () => (await (await page.request.get(`/api/games/${gameId}/view?viewer=p1`)).json()) as V;
  const act = async (action: Record<string, unknown>) => {
    const r = await page.request.post(`/api/games/${gameId}/actions`, { data: { action, as: "p1" } });
    expect(r.ok(), await r.text()).toBeTruthy();
  };
  for (let i = 0; i < 6 && (await view()).turn.phase !== "main1"; i++) await act({ type: "pass_priority" });
  // Krenko, Mob Boss (Alice's commander): "{T}: Create X 1/1 red Goblin creature tokens, where X is the number of Goblins you control."
  const id = Object.entries((await view()).cards).find(([, c]) => c.name === "Krenko, Mob Boss")![0];
  await act({ type: "move", card_ids: [id], to: { zone: "battlefield", player: "p1" }, x: 200, y: 60 });
  await act({ type: "tap", card_ids: [id], tapped: true });

  await page.goto(`/#/game/${gameId}`);
  const card = page.locator(`[data-card-id="${id}"]`).first();
  await card.click({ button: "right" });
  const rows = page.locator(".ctx-ability");
  await expect(rows).toHaveCount(1);
  await expect(rows.first()).toContainText("Create X 1/1 red Goblin creature tokens, where X is the number of Goblins you control.");
  await expect(rows.first()).toContainText("Already tapped");
  await expect(page.locator(".ctx-section").first()).toHaveText("Abilities");
  if (OUT) await page.locator(".ctx-menu").screenshot({ path: `${OUT}/ability-menu.png` });
  await page.keyboard.press("Escape");
  await act({ type: "tap", card_ids: [id], tapped: false });
  await card.click({ button: "right" });
  await expect(rows.first()).toContainText("Summoning sick"); // 302.6: it came under Alice's control this turn
  await page.keyboard.press("Escape");
  // Alice's next turn: Krenko can tap now
  for (let i = 0; i < 2; i++) await act({ type: "next_turn" });
  for (let i = 0; i < 6 && (await view()).turn.phase !== "main1"; i++) await act({ type: "pass_priority" });
  await card.click({ button: "right" });
  await expect(page.locator(".ctx-key")).toHaveText("1");
  if (OUT) await page.locator(".ctx-menu").screenshot({ path: `${OUT}/ability-menu-ready.png` });
  await page.keyboard.press("1"); // activates it: Krenko taps
  await expect(page.locator(".ctx-menu")).toHaveCount(0);
  await expect.poll(async () => ((await view()).cards[id] as unknown as { tapped?: boolean }).tapped).toBe(true);
});

test("a submenu's own submenu is drawn whole beside its row, also when its list is scrolled", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 }); // a laptop: the Effects list is longer than a submenu may be, so it scrolls
  const decks = await saveDecks(page);
  const res = await page.request.post("/api/games", { data: { name: "Menus", mode: "local", shuffle: false, first_player: 0,
    mulligan_rule: "none", players: [{ name: "Alice", deck_id: decks[0]!.id }, { name: "Bob", deck_id: decks[1]!.id }] } });
  const gameId = ((await res.json()) as { game: { id: string } }).game.id;
  const view = async () => (await (await page.request.get(`/api/games/${gameId}/view?viewer=p1`)).json()) as {
    cards: Record<string, { name: string; effects?: { name: string }[] }>;
  };
  const id = Object.entries((await view()).cards).find(([, c]) => c.name === "Krenko, Mob Boss")![0];
  const moved = await page.request.post(`/api/games/${gameId}/actions`, { data: { action: { type: "move", card_ids: [id], to: { zone: "battlefield", player: "p1" }, x: 200, y: 60 }, as: "p1" } });
  expect(moved.ok(), await moved.text()).toBeTruthy();
  await page.goto(`/#/game/${gameId}`);
  const card = page.locator(`[data-card-id="${id}"]`).first();
  // where the row is drawn, it is what the pointer meets: inside the window, not cut off by a scrolling box, nothing over it
  const met = (label: string) => page.locator(".ctx-menu .ctx-item", { hasText: label }).last().evaluate((row) => {
    const r = row.getBoundingClientRect();
    const inWindow = r.left >= 0 && r.top >= 0 && r.right <= window.innerWidth && r.bottom <= window.innerHeight;
    return inWindow && row.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2));
  });

  // the window ends before a third menu fits on the right: it opens on the left, over the first menu
  await card.click({ button: "right" });
  await menuPath(page, "Table tools", "Create copy");
  for (const label of ["Exact copy", "Several copies…"]) await expect.poll(() => met(label), label).toBe(true);
  await page.keyboard.press("Escape");

  // a row far down a list that scrolls: its submenu is beside it all the same
  await card.click({ button: "right" });
  await menuPath(page, "Effects", "Protection from…");
  expect(await page.locator(".ctx-sub > .ctx-rows").first().evaluate((list) => list.scrollTop)).toBeGreaterThan(0);
  for (const label of ["white", "everything"]) await expect.poll(() => met(label), label).toBe(true);
  const [row, sub] = await Promise.all(["Protection from…", "white"].map((l) => page.locator(".ctx-menu .ctx-item", { hasText: l }).last().boundingBox()));
  expect(sub!.x).toBeGreaterThanOrEqual(row!.x + row!.width); // to the right of its row,
  expect(sub!.y).toBeLessThanOrEqual(row!.y + row!.height); // and level with it (moved up only as far as the window's end asks)
  await menuPath(page, "red");
  await expect.poll(async () => (await view()).cards[id]!.effects?.map((e) => e.name)).toEqual(["Protection from red"]);
});
