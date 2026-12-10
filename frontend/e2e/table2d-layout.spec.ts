import { expect, test, type Page } from "@playwright/test";
import { saveDecks } from "./helpers";

/** The 2D table's layout on a laptop and a big screen: nothing lies on my rail's buttons, the stack and the dial keep clear of the boards. */
type Box = { x: number; y: number; width: number; height: number };
const meets = (a: Box, b: Box) => a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height;

/** A 4-seat hot-seat table: 10 permanents on my mat, 9 on each other, 7 cards in every hand. */
async function table(page: Page, vp: { width: number; height: number }, opts: { renderer?: "2d" | "3d"; automation?: string } = {}) {
  await page.setViewportSize(vp);
  await page.addInitScript((r) => {
    localStorage.setItem("fyodor.welcomeDone", "1");
    localStorage.setItem("fyodor.tips.seen", JSON.stringify(["off"]));
    localStorage.setItem("fyodor.renderer", r);
  }, opts.renderer ?? "2d");
  const decks = await saveDecks(page);
  const res = await page.request.post("/api/games", { data: { name: "Layout", mode: "local", shuffle: false, mulligan_rule: "none", first_player: 0,
    automation: opts.automation ?? "full", players: ["Alice", "Bob", "Casey", "Jordan"].map((name, i) => ({ name, deck_id: decks[i % 2]!.id })) } });
  const gid = ((await res.json()) as { game: { id: string } }).game.id;
  const act = async (action: Record<string, unknown>) => {
    const r = await page.request.post(`/api/games/${gid}/actions`, { data: { action } });
    expect(r.ok(), await r.text()).toBeTruthy();
  };
  const view = async (v = "p1") => (await (await page.request.get(`/api/games/${gid}/view?viewer=${v}`)).json()) as { seat_order: string[]; zones: Record<string, string[]> };
  for (const [s, pid] of (await view()).seat_order.entries()) {
    const k = s === 0 ? 10 : 9;
    await act({ type: "draw", player: pid, count: k + 7 });
    const hand = (await view(pid)).zones[`${pid}:hand`]!;
    for (const [i, cid] of hand.slice(0, k).entries()) await act({ type: "move", card_ids: [cid], to: { zone: "battlefield", player: pid }, x: 20 + (i % 10) * 95, y: 30 + Math.floor(i / 10) * 140 });
  }
  await page.goto(`/#/game/${gid}`);
  await expect(page.locator(".game-screen")).toBeVisible();
  const intro = page.getByTestId("game-intro");
  if (await intro.isVisible().catch(() => false)) await page.keyboard.press("Escape");
  await page.mouse.move(600, 4);
  return { gid, act, view };
}

/** How many of these elements are the topmost thing at their own centre. */
const hits = (page: Page, sel: string) => page.locator(sel).evaluateAll((els) => els.filter((e) => {
  const r = e.getBoundingClientRect();
  const top = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
  return !!top && (top === e || e.contains(top));
}).length);

const boxes = (page: Page, sel: string) => page.locator(sel).evaluateAll((els) => els.map((e) => { const r = e.getBoundingClientRect(); return { x: r.x, y: r.y, width: r.width, height: r.height }; }));

for (const vp of [{ width: 1366, height: 768 }, { width: 1366, height: 657 }, { width: 1920, height: 1080 }]) {
  test(`2D ${vp.width}x${vp.height}: my seat buttons and piles are clickable, Flip sits in the tray row`, async ({ page }) => {
    const t = await table(page, vp);
    await t.act({ type: "move", card_ids: [(await t.view()).zones["p1:hand"]![0]], to: { zone: "library", player: "p1" } }); // (a card to draw)
    const chips = ".player-area.mine [data-testid^=seat-btn-]";
    await expect(page.locator(chips)).toHaveCount(7);
    await expect.poll(() => hits(page, chips)).toBe(7);
    expect(await hits(page, ".player-area.mine .zone-rail .pile")).toBe(await page.locator(".player-area.mine .zone-rail .pile").count());
    const fit = await page.locator(".player-area.mine .area-side").evaluate((e) => e.scrollHeight <= e.clientHeight);
    expect(fit).toBe(true);
    const flip = await page.getByTestId("flip-table").boundingBox();
    expect(flip!.y).toBeGreaterThanOrEqual(vp.height - 42);
    const before = await page.locator("main.table > .hand .hand-card").count();
    await page.getByTestId("seat-btn-draw").click();
    await expect.poll(() => page.locator("main.table > .hand .hand-card").count()).toBe(before + 1);
  });
}

test("2D 1366x768: the From exile row keeps off my rail", async ({ page }) => {
  await table(page, { width: 1366, height: 768 });
  // a stand-in row with the real class (no table here has a card castable from exile)
  await page.evaluate(() => {
    const s = document.createElement("section");
    s.className = "exile-castables plaque";
    s.style.width = "244px"; s.style.height = "166px";
    document.body.appendChild(s);
  });
  await expect.poll(() => hits(page, ".player-area.mine [data-testid^=seat-btn-]")).toBe(7);
  expect(await hits(page, ".player-area.mine .zone-rail .pile")).toBe(await page.locator(".player-area.mine .zone-rail .pile").count());
});

for (const vp of [{ width: 1366, height: 768 }, { width: 1920, height: 1080 }]) {
  test(`3D ${vp.width}x${vp.height}: Flip keeps off the hand count and mana readout`, async ({ page }) => {
    await table(page, vp, { renderer: "3d" });
    const tools = await page.locator(".hand-tools").boundingBox();
    const flip = await page.getByTestId("flip-table").boundingBox();
    expect(tools && flip).toBeTruthy();
    expect(meets(tools!, flip!)).toBe(false);
  });

  test(`2D ${vp.width}x${vp.height}: the stack column keeps clear of the opponents' boards`, async ({ page }) => {
    const t = await table(page, vp);
    const hand = (await t.view()).zones["p1:hand"]!;
    for (const c of hand.slice(0, 3)) await t.act({ type: "move", card_ids: [c], to: { zone: "stack" } });
    const wrap = page.locator(".rules-stack-wrap");
    await expect(wrap).toBeVisible();
    await page.waitForTimeout(400);
    const w = (await wrap.boundingBox())!;
    const under = (await boxes(page, ".opponents [data-card-id]")).filter((b) => b.width > 0 && meets(b, w));
    expect(under).toHaveLength(0);
    const dial = (await page.locator(".turn-dial-wrap").boundingBox())!;
    expect(w.y + w.height).toBeLessThanOrEqual(dial.y);
    const strips = await page.locator(".opponents .seat-strip").evaluateAll((els) => els.map((e) => ({ over: e.scrollWidth - e.clientWidth, h: e.clientHeight })));
    for (const s of strips) { expect(s.over).toBeLessThanOrEqual(0); expect(s.h).toBeLessThanOrEqual(112); }
  });
}
