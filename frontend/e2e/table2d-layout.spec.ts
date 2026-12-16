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

const mineUnder = async (page: Page, sel: string) => {
  const b = await page.locator(sel).boundingBox();
  if (!b) return 0;
  return (await boxes(page, ".player-area.mine .battlefield [data-card-id]")).filter((c) => c.width > 0 && meets(c, b)).length;
};

test("2D 1366x768: opening the log moves my cards out from under the dial", async ({ page }) => {
  await table(page, { width: 1366, height: 768 });
  await page.locator(".log-pill").click();
  await expect(page.locator(".log-drawer.open")).toBeVisible();
  await expect.poll(() => mineUnder(page, ".turn-dial-wrap")).toBe(0);
  expect(await mineUnder(page, ".log-drawer")).toBe(0);
  await page.locator(".log-close").click();
  await expect.poll(() => mineUnder(page, ".turn-dial-wrap")).toBe(0);
});

for (const vp of [{ width: 1366, height: 768 }, { width: 1920, height: 1080 }]) {
  test(`2D ${vp.width}x${vp.height}: Look keeps my plaque and seat buttons whole and the dial off the other boards`, async ({ page }) => {
    await table(page, vp);
    await page.getByTestId("look-p2").click();
    await expect(page.getByTestId("look-p2")).toHaveAttribute("aria-pressed", "true");
    await expect(page.getByTestId("look-p2")).toHaveText("Whole table");
    await expect(page.getByTestId("look-p2")).not.toHaveClass(/ghost/);
    await page.waitForTimeout(400);
    const plate = (await page.locator(".player-area.mine .t3d-seat").boundingBox())!;
    expect(plate.y).toBeGreaterThanOrEqual(0);
    expect(plate.y + plate.height).toBeLessThanOrEqual(vp.height - 100);
    expect(await hits(page, ".player-area.mine [data-testid^=seat-btn-]")).toBe(7);
    const dial = (await page.locator(".turn-dial-wrap").boundingBox())!;
    expect((await boxes(page, ".opponents [data-card-id]")).filter((c) => c.width > 0 && meets(c, dial))).toHaveLength(0);
  });

  test(`2D ${vp.width}x${vp.height}: the zone browser starts right of my rail and fades while a card is dragged out`, async ({ page }) => {
    const t = await table(page, vp);
    await t.act({ type: "move", card_ids: (await t.view()).zones["p1:hand"]!.slice(0, 3), to: { zone: "graveyard", player: "p1" } });
    await page.locator('[data-drop="p1:graveyard"]').click();
    const zb = page.locator(".zone-browser");
    await expect(zb).toBeVisible();
    const rail = (await page.locator(".player-area.mine .area-side").boundingBox())!;
    expect((await zb.boundingBox())!.x).toBeGreaterThanOrEqual(rail.x + rail.width);
    expect(await hits(page, ".player-area.mine .t3d-seat .seat-who, .player-area.mine .pile.library")).toBe(2);
    const card = (await zb.locator("[data-card-id]").first().boundingBox())!;
    await page.mouse.move(card.x + card.width / 2, card.y + card.height / 2);
    await page.mouse.down();
    await page.mouse.move(card.x + card.width / 2 + 20, card.y + card.height / 2 - 20, { steps: 4 });
    await expect(zb).toHaveCSS("opacity", "0.25");
    await page.mouse.up();
  });

  test(`2D ${vp.width}x${vp.height}: opponents' strips are one card tall with named piles`, async ({ page }) => {
    await table(page, vp);
    const strips = await page.locator(".opponents .seat-strip").evaluateAll((els) => els.map((e) => ({ h: e.clientHeight, over: e.scrollWidth - e.clientWidth })));
    for (const s of strips) { expect(s.h).toBeLessThanOrEqual(84); expect(s.over).toBeLessThanOrEqual(0); }
    const label = page.locator(".opponents .pile.graveyard .pile-label .pl-strip").first();
    await expect(label).toBeVisible();
    await expect(label).toHaveText("Grave");
    await expect(page.locator(".opponents .pile.graveyard .pile-label .pl-rail").first()).toBeHidden();
    const small = await page.locator(".pile-label, .command-label").evaluateAll((els) => els.filter((e) => (e as HTMLElement).offsetParent && parseFloat(getComputedStyle(e).fontSize) < 11).length);
    expect(small).toBe(0);
    expect(await hits(page, ".opponents .tax-btn")).toBe(3);
    expect(await hits(page, ".opponents .seat-look")).toBe(3);
  });
}

test("2D 1366x768: piles open from the keyboard; small controls are at least 24px", async ({ page }) => {
  const t = await table(page, { width: 1366, height: 768 });
  await expect(page.getByRole("button", { name: /graveyard/i })).toHaveCount(4);
  await page.getByRole("button", { name: /^Alice's graveyard/ }).focus();
  await page.keyboard.press("Enter");
  await expect(page.locator(".zone-browser")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.locator(".zone-browser")).toHaveCount(0);
  await page.getByRole("button", { name: /^Bob's exile/ }).focus();
  await page.keyboard.press(" ");
  await expect(page.locator(".zone-browser")).toBeVisible();
  await page.keyboard.press("Escape");
  for (const id of ["hold-priority", "full-control"]) expect((await page.getByTestId(id).boundingBox())!.height).toBeGreaterThanOrEqual(24);
  await page.locator(".player-area.opponent .t3d-seat").first().hover();
  const step = (await page.getByTestId("life-plus-p2").boundingBox())!;
  expect(Math.round(step.width)).toBe(24);
  expect(await page.locator(".seat-2d .t3d-flag").first().evaluate((e) => getComputedStyle(e).fontSize)).toBe("11px");
  void t;
});

test("2D: the empty Stack pill is a drop place, not a button; Help drops the 3D rows and opens the guide", async ({ page }) => {
  await table(page, { width: 1366, height: 768 }, { automation: "off" });
  const pill = page.locator(".stack-pill");
  expect(await pill.evaluate((e) => e.tagName)).toBe("DIV");
  await expect(pill).toHaveAttribute("data-drop", "stack");
  await expect(page.getByRole("button", { name: "Stack", exact: true })).toHaveCount(0);
  await page.getByRole("button", { name: "Help" }).click();
  await expect(page.locator(".modal")).toBeVisible();
  await expect(page.locator(".modal")).not.toContainText("On the 3D table");
  await expect(page.locator(".modal")).not.toContainText("3D table:");
  await page.getByTestId("help-first-game-guide").click();
  await expect(page.getByTestId("first-game-guide")).toBeVisible();
});
