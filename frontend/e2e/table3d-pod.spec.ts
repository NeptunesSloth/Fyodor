import { expect, test, type Page } from "@playwright/test";
import { ALICE_DECK, BOB_DECK, pixels } from "./helpers";

/**
 * The 3D table at three or more seats, read at its own distance: tiles, hearts and seat buttons sized for the pod's
 * farther camera; seat chips, name tags and the selection toolbar keeping clear of each other; the camera strip naming
 * the view it is in.
 */

async function podTable(page: Page, n: number, perSeat: number, automation = "off") {
  await page.addInitScript(() => {
    localStorage.setItem("fyodor.renderer", "3d");
    localStorage.setItem("fyodor.welcomeDone", "1");
    localStorage.setItem("fyodor.coach3d", "done");
    localStorage.setItem("fyodor.tips.seen", JSON.stringify(["off"]));
    localStorage.setItem("fyodor.profiles", JSON.stringify({ version: 2, active: "t", profiles: [{ id: "t", name: "Alice", avatar: "A", prefs: { plane: "dominaria", ambience: false } }] }));
  });
  for (const text of [ALICE_DECK, BOB_DECK]) expect((await page.request.post("/api/decks", { data: { text } })).ok()).toBeTruthy();
  const decks = (await (await page.request.get("/api/decks")).json()) as { id: string }[];
  const res = await page.request.post("/api/games", {
    data: {
      name: "Pod", format: "commander", mode: "local", shuffle: false, first_player: 0, auto_untap: true, mulligan_rule: "none", automation,
      players: ["Alice", "Bob", "Casey", "Jordan"].slice(0, n).map((name, i) => ({ name, deck_id: decks[i % decks.length]!.id })),
    },
  });
  expect(res.ok()).toBeTruthy();
  const gameId = ((await res.json()) as { game: { id: string } }).game.id;
  const act = async (action: Record<string, unknown>, as?: string) => {
    const r = await page.request.post(`/api/games/${gameId}/actions`, { data: { action, ...(as ? { as } : {}) } });
    expect(r.ok(), await r.text()).toBeTruthy();
  };
  const view = async (viewer = "p1") => (await (await page.request.get(`/api/games/${gameId}/view?viewer=${viewer}`)).json()) as { seat_order: string[]; zones: Record<string, string[]>; players: { id: string; life: number }[] };
  const v = await view();
  for (const pid of v.seat_order) {
    await act({ type: "draw", player: pid, count: perSeat + 3 });
    const ids = (await view(pid)).zones[`${pid}:hand`]!.slice(0, perSeat);
    for (const [i, cid] of ids.entries()) await act({ type: "move", card_ids: [cid], to: { zone: "battlefield", player: pid }, x: 20 + (i % 10) * 95, y: 30 + Math.floor(i / 10) * 140 });
  }
  await page.goto(`/#/game/${gameId}`);
  await expect(page.getByTestId("table-3d")).toBeVisible({ timeout: 30_000 });
  await expect.poll(() => page.evaluate(() => window.__fyodor3d?.stats().cards ?? 0), { timeout: 20_000 }).toBeGreaterThanOrEqual(perSeat * n);
  await page.evaluate(() => window.__fyodor3d!.nextFrame!());
  await page.waitForTimeout(800); // the camera settles on the seat view
  return { gameId, act, view };
}

/** The smallest left-to-right step between two of a player's tiles lying in one row on screen. */
async function pitch(page: Page, ids: string[]): Promise<number> {
  const pts = (await page.evaluate((list) => list.map((id) => window.__fyodor3d!.cardAt(id)), ids)).filter((p): p is { x: number; y: number } => !!p);
  let best = Infinity;
  for (const a of pts) for (const b of pts) if (a !== b && Math.abs(a.y - b.y) < 3 && Math.abs(a.x - b.x) > 2) best = Math.min(best, Math.abs(a.x - b.x));
  return best;
}

for (const [vw, vh, tile, heart, button] of [[1920, 1080, 95, 42, 36], [1366, 768, 61, 27, 24]] as const) {
  test(`4 players at ${vw}x${vh}: tiles, hearts and seat buttons are sized for the pod's camera`, async ({ page }) => {
    test.slow();
    await page.setViewportSize({ width: vw, height: vh });
    const { act, view } = await podTable(page, 4, 4);
    const mine = (await view()).zones["p1:battlefield"]!;
    expect(await pitch(page, mine)).toBeGreaterThanOrEqual(tile);
    for (const p of ["p1", "p2", "p3", "p4"]) {
      const [a, b] = await page.evaluate((pid) => [window.__fyodor3d!.heartAt(pid, 1), window.__fyodor3d!.heartAt(pid, -1)], p);
      expect(Math.abs(a!.x - b!.x), p).toBeGreaterThanOrEqual(heart);
    }
    for (const pr of await page.evaluate(() => window.__fyodor3d!.pairs!())) expect(pr).toMatchObject({ fit: 1, overMat: false, overButton: false });
    const [draw, untap] = await page.evaluate(() => [window.__fyodor3d!.buttonAt("draw"), window.__fyodor3d!.buttonAt("untap")]);
    expect(Math.abs(draw!.x - untap!.x)).toBeGreaterThanOrEqual(button);
    // still controls: a click on a heart's + half gains a life, the Draw medallion draws
    const p2 = await page.evaluate(() => window.__fyodor3d!.heartAt("p2", 1));
    await page.mouse.click(p2!.x, p2!.y);
    await expect.poll(async () => (await view()).players.find((p) => p.id === "p2")!.life).toBe(41);
    const hand = (await view()).zones["p1:hand"]!.length;
    await page.mouse.click(draw!.x, draw!.y);
    await expect.poll(async () => (await view()).zones["p1:hand"]!.length).toBe(hand + 1);
    void act;
  });
}

test("1v1 at 1920x1080: tiles and hearts keep the duel's size", async ({ page }) => {
  test.slow();
  await page.setViewportSize({ width: 1920, height: 1080 });
  const { view } = await podTable(page, 2, 4);
  const p = await pitch(page, (await view()).zones["p1:battlefield"]!);
  expect(p).toBeGreaterThan(95);
  expect(p).toBeLessThan(118);
});

type Box = { left: number; top: number; right: number; bottom: number };
const meets = (a: Box, b: Box) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
const boxOf = (page: Page, sel: string) => page.locator(sel).evaluateAll((ns) => ns.map((n) => {
  const r = n.getBoundingClientRect();
  return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, shown: getComputedStyle(n).visibility !== "hidden" && r.width > 0 };
}));
/** A heart's box on the page, from its two halves (heartAt ±1 lies 0.42 of its width from its middle). */
async function heartBox(page: Page, p: string): Promise<Box | null> {
  const [a, b, m] = await page.evaluate((pid) => [window.__fyodor3d!.heartAt(pid, -1), window.__fyodor3d!.heartAt(pid, 1), window.__fyodor3d!.heartAt(pid)], p);
  if (!a || !b || !m) return null;
  const half = Math.abs(b.x - a.x) / 0.84 / 2;
  return { left: m.x - half, right: m.x + half, top: m.y - half, bottom: m.y + half };
}
const rest = (page: Page) => page.waitForTimeout(1500); // the camera eases to its new view

test("4 players: the camera strip names a close-up or a moved view; off-screen seat chips hide", async ({ page }) => {
  test.slow();
  await page.setViewportSize({ width: 1920, height: 1080 });
  const { act, view } = await podTable(page, 4, 3);
  const strip = page.getByRole("toolbar", { name: "Camera" });
  // a spell on the stack: K looks at it, and the strip says so, Seat beside it as the way back
  await act({ type: "move", card_ids: [(await view("p2")).zones["p2:hand"]![0]], to: { zone: "stack" } }, "p2");
  await page.mouse.move(960, 500);
  await page.waitForTimeout(1000); // (the view with the spell reaches the page)
  await page.keyboard.press("k");
  await expect(strip).toContainText("Stack");
  await expect(strip.getByRole("button", { name: /^Seat/ })).toBeVisible();
  expect((await strip.boundingBox())!.width).toBeGreaterThan(60);
  await page.keyboard.press("Escape");
  await expect(strip).not.toContainText("Stack");
  // a moved view: Free look, and the table keeps the same keep-out
  await rest(page);
  const keep = (await page.evaluate(() => window.__fyodor3d!.framing!())).keepOut[0];
  const box = (await page.getByTestId("table-3d").boundingBox())!;
  await page.mouse.move(box.x + 900, box.y + 500);
  await page.mouse.down({ button: "right" });
  await page.mouse.move(box.x + 1020, box.y + 500, { steps: 8 });
  await page.mouse.up({ button: "right" });
  await expect(strip).toContainText("Free look");
  await page.waitForTimeout(400);
  expect((await page.evaluate(() => window.__fyodor3d!.framing!())).keepOut[0]).toEqual(keep);
  await strip.hover();
  await strip.getByRole("button", { name: /^Seat/ }).click();
  await page.mouse.move(960, 500);
  await expect(strip).not.toContainText("Free look");
  expect((await page.evaluate(() => window.__fyodor3d!.framing!())).adjust).toEqual({ yaw: 0, pitch: 0, zoom: 1, panX: 0, panZ: 0 });
  // a pointer click leaves no focus on the strip (it would keep every button showing)
  await strip.hover();
  await strip.getByRole("button", { name: /^Table/ }).click();
  await page.mouse.move(960, 500);
  await page.keyboard.press("1");
  expect(await page.evaluate(() => !!document.activeElement?.closest(".t3d-cams"))).toBe(false);
  await expect(strip.locator("button:visible")).toHaveCount(1);

  // looking at the next player's side: a chip shows only with its heart on the canvas, and off the corner controls
  await page.keyboard.press("2");
  await rest(page);
  const canvas = (await page.getByTestId("table-3d").boundingBox())!;
  const controls = (await Promise.all([".stack-pill", ".flip-anchor", ".tool-tray"].map((s) => boxOf(page, s)))).flat().filter((b) => b.shown);
  const anchors = await page.locator(".t3d-plate-anchor").evaluateAll((ns) => ns.map((n) => ({ hidden: (n as HTMLElement).style.visibility === "hidden", r: n.firstElementChild!.getBoundingClientRect().toJSON() as { left: number; top: number; right: number; bottom: number } })));
  const players = ["p1", "p2", "p3", "p4"];
  for (const [i, a] of anchors.entries()) {
    if (a.hidden) continue;
    const h = await page.evaluate((p) => window.__fyodor3d!.heartAt(p), players[i]!);
    expect(h!.x).toBeGreaterThan(canvas.x);
    expect(h!.x).toBeLessThan(canvas.x + canvas.width);
    for (const c of controls) expect(meets(a.r, c), players[i]).toBe(false);
  }
  await page.keyboard.press("1");
  await rest(page);
  await expect(page.locator(".t3d-plate-anchor")).toHaveCount(4);
  expect(await page.locator(".t3d-plate-anchor").evaluateAll((ns) => ns.filter((n) => (n as HTMLElement).style.visibility !== "hidden").length)).toBe(4);
});

test("4 players: a pile says whose it is and how many; a click on a library opens its menu, a double-click on mine draws", async ({ page }) => {
  test.slow();
  await page.setViewportSize({ width: 1920, height: 1080 });
  const { act, view } = await podTable(page, 4, 2);
  await act({ type: "move", card_ids: [(await view()).zones["p1:hand"]![0]], to: { zone: "graveyard", player: "p1" } });
  await page.waitForTimeout(600);
  const at = (p: string, z: string) => page.evaluate(([pp, zz]) => window.__fyodor3d!.pileAt!(pp!, zz!), [p, z]);
  const grave = (await at("p1", "graveyard"))!;
  await page.mouse.move(grave.x, grave.y);
  const canvas = page.locator(".table3d-canvas");
  await expect.poll(() => canvas.getAttribute("title")).toMatch(/^Your graveyard \(\d+\)$/);
  expect(await canvas.evaluate((c) => (c as HTMLElement).style.cursor)).toBe("pointer");
  const lib = (await at("p1", "library"))!;
  await page.mouse.click(lib.x, lib.y);
  await page.waitForTimeout(450);
  await expect(page.locator(".ctx-menu, [role=menu]").first()).toContainText(/Your library \(\d+\)/);
  await page.keyboard.press("Escape");
  await expect(page.locator(".ctx-menu, [role=menu]")).toHaveCount(0);
  const hand = (await view()).zones["p1:hand"]!.length;
  await page.mouse.dblclick(lib.x, lib.y);
  await expect.poll(async () => (await view()).zones["p1:hand"]!.length).toBe(hand + 1);
  await page.waitForTimeout(450);
  await expect(page.locator(".ctx-menu, [role=menu]")).toHaveCount(0);
  const theirs = (await at("p2", "library"))!;
  await page.mouse.click(theirs.x, theirs.y);
  await expect(page.locator(".ctx-menu, [role=menu]").first()).toContainText(/Bob's library \(\d+\)/, { timeout: 300 });
  await page.keyboard.press("Escape");
  // zoomed in on Bob's side, the names are drawn for that zoom; back in my seat, for the seat view
  await page.mouse.move(960, 500);
  await page.keyboard.press("2");
  await expect.poll(() => page.evaluate(() => window.__fyodor3d!.framing!().tileZoom), { timeout: 8000 }).toBe(2);
  await page.keyboard.press("1");
  await expect.poll(() => page.evaluate(() => window.__fyodor3d!.framing!().tileZoom), { timeout: 8000 }).toBe(1);
});

for (const [vw, vh] of [[1920, 1080], [1366, 768]] as const) {
  test(`4 players at ${vw}x${vh}: name tags, the selection toolbar and the corner controls keep off each other and the seats`, async ({ page }) => {
    test.slow();
    await page.setViewportSize({ width: vw, height: vh });
    const { act, view } = await podTable(page, 4, 6);
    // the mats are the plane's baize, not the wood
    if (vw === 1366) {
      const spot = (await page.evaluate(() => window.__fyodor3d!.battlefieldAt("p1", 10, 530)))!;
      const rgb = async (x: number, y: number) => {
        const p = pixels(await page.screenshot({ clip: { x: x - 3, y: y - 3, width: 6, height: 6 } }));
        const m = [0, 1, 2].map((c) => { let s = 0; for (let i = 0; i < 36; i++) s += p.data[i * p.ch + c]!; return s / 36; });
        return m as [number, number, number];
      };
      const [r, g, b] = await rgb(spot.x, spot.y);
      const max = Math.max(r, g, b), d = max - Math.min(r, g, b);
      const hue = d === 0 ? 0 : max === r ? (((g - b) / d) % 6) * 60 : max === g ? ((b - r) / d + 2) * 60 : ((r - g) / d + 4) * 60;
      expect((hue + 360) % 360).toBeGreaterThanOrEqual(150);
      expect((hue + 360) % 360).toBeLessThanOrEqual(230);
      const wood = (await page.evaluate(() => window.__fyodor3d!.battlefieldAt("p1", 10, -70)))!; // (the aisle beside my mat's far corner)
      const [wr, wg, wb] = await rgb(wood.x, wood.y);
      expect(Math.abs(r - wr) + Math.abs(g - wg) + Math.abs(b - wb)).toBeGreaterThanOrEqual(40);
    }
    const seatBoxes: Box[] = [];
    for (const p of ["p1", "p2", "p3", "p4"]) seatBoxes.push((await heartBox(page, p))!);
    seatBoxes.push(...(await boxOf(page, ".t3d-plate-anchor > *")).filter((b) => b.shown));
    // every card's name: no two tags meet, none on a heart or a chip
    await page.mouse.move(vw / 2, 300);
    await page.keyboard.press("v");
    await page.waitForTimeout(800);
    const tags = (await boxOf(page, ".t3d-tag")).filter((b) => b.shown);
    expect(tags.length).toBeGreaterThan(8);
    for (const [i, a] of tags.entries()) {
      for (const b of tags.slice(i + 1)) expect(meets(a, b)).toBe(false);
      for (const s of seatBoxes) expect(meets(a, s)).toBe(false);
    }
    await page.keyboard.press("v");
    // my front-row creature selected: its toolbar is off my chip and heart
    const mine = (await view()).zones["p1:battlefield"]!;
    const pts = (await page.evaluate((ids) => ids.map((id) => window.__fyodor3d!.cardAt(id)), mine)).filter((p): p is { x: number; y: number } => !!p);
    const front = pts.reduce((a, b) => (b.y < a.y ? b : a));
    await page.mouse.click(front.x, front.y);
    const bar = page.getByTestId("selection-bar");
    await expect(bar).toBeVisible();
    await page.waitForTimeout(500);
    const bb = (await bar.boundingBox())!;
    for (const s of seatBoxes) expect(meets({ left: bb.x, top: bb.y, right: bb.x + bb.width, bottom: bb.y + bb.height }, s)).toBe(false);
    await page.keyboard.press("Escape");
    // an attacker: the corner column (Hand sort, Hand N, Flip, Combat) does not overlap
    await act({ type: "attack", card_ids: [mine[0]], target: { kind: "player", id: "p2" } });
    await expect(page.getByTestId("combat-view-toggle")).toBeVisible();
    const ids = ["combat-view-toggle", "hand-browse", "hand-sort", "flip-table"];
    const corner = await Promise.all(ids.map(async (id) => (await page.getByTestId(id).boundingBox())!));
    for (const [i, a] of corner.entries()) for (const b of corner.slice(i + 1)) {
      expect(meets({ left: a.x, top: a.y, right: a.x + a.width, bottom: a.y + a.height }, { left: b.x, top: b.y, right: b.x + b.width, bottom: b.y + b.height }), `${ids[i]}`).toBe(false);
    }
    // the Flip button is a steel chip in the tool tray
    const flip = page.getByTestId("flip-table");
    expect(await flip.evaluate((n) => getComputedStyle(n).backgroundImage !== "none" || getComputedStyle(n).backgroundColor !== "rgba(0, 0, 0, 0)")).toBe(true);
    expect(await flip.evaluate((n) => !!n.closest(".tool-tray"))).toBe(true); // (Flip lives in the tool tray beside the hand sort)
  });
}

test("4 players: the recap of the others' turns stands above the turn dial, off my hand", async ({ page }) => {
  test.slow();
  await page.setViewportSize({ width: 1366, height: 768 });
  const { act, view } = await podTable(page, 4, 1);
  for (const p of ["p2", "p3", "p4"]) {
    await act({ type: "next_turn" });
    await act({ type: "move", card_ids: [(await view(p)).zones[`${p}:hand`]![0]], to: { zone: "battlefield", player: p }, x: 400, y: 200 }, p);
  }
  await act({ type: "next_turn" });
  const recap = page.getByTestId("turn-recap");
  await expect(recap).toBeVisible({ timeout: 10_000 });
  await page.waitForTimeout(400);
  const r = (await recap.boundingBox())!;
  const dial = (await page.locator(".turn-dial-wrap").boundingBox())!;
  expect(r.x).toBeGreaterThanOrEqual(dial.x - 1);
  expect(r.x + r.width).toBeLessThanOrEqual(dial.x + dial.width + 1);
  expect(r.y + r.height).toBeLessThanOrEqual(dial.y - 4);
  expect(r.y).toBeGreaterThanOrEqual(52);
  for (const h of (await boxOf(page, ".hand-cards")).filter((b) => b.shown)) expect(meets({ left: r.x, top: r.y, right: r.x + r.width, bottom: r.y + r.height }, h)).toBe(false);
});

for (const [vw, vh] of [[1920, 1080], [1366, 768]] as const) {
  test(`4 players at ${vw}x${vh}: the seat chip says Turn and Priority in words, at a readable size`, async ({ page }) => {
    test.slow();
    await page.setViewportSize({ width: vw, height: vh });
    const { act, view } = await podTable(page, 4, 2, "assisted");
    type Rules = { turn: { active_player: string }; rules?: { priority?: string } };
    await act({ type: "next_turn" });
    await act({ type: "pass_priority" }, "p2"); // (Bob passes his untap step: his main phase, his priority)
    await expect.poll(async () => { const v = (await view("p2")) as unknown as Rules; return `${v.turn.active_player} ${v.rules?.priority}`; }).toBe("p2 p2");
    const chip = page.locator(".t3d-chip[data-player-id=p2]");
    await expect(chip.locator(".t3d-flag.turn")).toHaveText("Turn");
    await expect(chip.locator(".t3d-flag.prio")).toHaveText("Priority");
    await expect(page.locator(".t3d-chip:not([data-player-id=p2]) .t3d-flag")).toHaveCount(0);
    for (const sel of [".t3d-flag.turn", ".t3d-flag.prio"]) {
      const onScreen = await chip.locator(sel).evaluate((n) => parseFloat(getComputedStyle(n).fontSize) * parseFloat(getComputedStyle(n).getPropertyValue("--plate-k") || "1"));
      expect(onScreen).toBeGreaterThanOrEqual(10.9);
    }
    // the tabs sit inside the chip, which keeps one height with or without them
    const box = await chip.evaluate((n) => {
      const m = n.querySelector(".t3d-seat-main")!.getBoundingClientRect(), f = n.querySelector(".t3d-seat-flags")!.getBoundingClientRect();
      return { in: f.top >= m.top - 0.5 && f.bottom <= m.bottom + 0.5 && f.left >= m.left - 0.5 };
    });
    expect(box.in).toBe(true);
    const hs = await page.locator(".t3d-chip .t3d-seat-main").evaluateAll((ns) => ns.map((n) => n.getBoundingClientRect().height));
    expect(Math.max(...hs) - Math.min(...hs)).toBeLessThanOrEqual(1.5);
    for (const pr of await page.evaluate(() => window.__fyodor3d!.pairs!())) expect(pr).toMatchObject({ overMat: false, overButton: false });
  });
}

for (const [n, vw, vh] of [[4, 1920, 1080], [4, 1366, 768], [2, 1366, 768]] as const) {
  test(`${n} players at ${vw}x${vh}: a seat's player panel opens at full size, inside the window`, async ({ page }) => {
    test.slow();
    await page.setViewportSize({ width: vw, height: vh });
    await podTable(page, n, 2);
    for (const seat of n === 4 ? ["p1", "p3"] : ["p1", "p2"]) {
      await page.getByTestId(`seat-${seat}`).click();
      const panel = page.getByTestId("seat-panel");
      await expect(panel).toBeVisible();
      const m = await panel.evaluate((el) => {
        const r = el.getBoundingClientRect();
        const ratio = r.width / (el as HTMLElement).offsetWidth;
        return { ratio, name: parseFloat(getComputedStyle(el.querySelector(".pp-name")!).fontSize) * ratio, top: r.top, bottom: r.bottom, left: r.left, right: r.right };
      });
      expect(m.ratio, seat).toBeGreaterThanOrEqual(0.99);
      expect(m.ratio, seat).toBeLessThanOrEqual(1.01);
      expect(m.name, seat).toBeGreaterThanOrEqual(14);
      expect(m.top, seat).toBeGreaterThanOrEqual(52);
      expect(m.bottom, seat).toBeLessThanOrEqual(vh - 8);
      expect(m.left, seat).toBeGreaterThanOrEqual(8);
      expect(m.right, seat).toBeLessThanOrEqual(vw - 8);
      await page.keyboard.press("Escape");
      await expect(panel).toHaveCount(0);
    }
  });
}
