import { expect, test, type Page } from "@playwright/test";
import { saveDecks, seatToken } from "./helpers";

/**
 * The table bar at a laptop's 1366x768 with one bot (the widest bar a two-seat table has): nothing scrolls sideways, the table's
 * name and End game show, More opens under its button and ends inside the window, and More, Concede… asks in a dialog.
 */
async function botTable(page: Page, renderer: "2d" | "3d"): Promise<string> {
  await page.addInitScript((r) => {
    localStorage.setItem("fyodor.renderer", r);
    localStorage.setItem("fyodor.welcomeDone", "1");
    localStorage.setItem("fyodor.coach3d", "done");
    localStorage.setItem("fyodor.tips.seen", JSON.stringify(["off"]));
  }, renderer);
  await page.setViewportSize({ width: 1366, height: 768 });
  const [mine, theirs] = await saveDecks(page);
  await page.goto("/#/play");
  await page.getByTestId("format-sandbox").check();
  await page.getByTestId("host-deck").click();
  await page.getByTestId(`pick-deck-${mine!.id}`).click();
  await page.getByTestId("add-bot").click();
  await page.getByTestId(`pick-deck-${theirs!.id}`).click();
  await page.getByTestId("create-game").click();
  await page.waitForURL(/#\/game\//);
  await page.getByTestId("mull-keep").click({ timeout: 30_000 });
  await expect(page.getByTestId("mulligan")).toHaveCount(0);
  await expect(page.getByTestId("bot-speed")).toBeVisible();
  return page.url().split("#/game/")[1]!.split(/[?/]/)[0]!;
}

for (const renderer of ["2d", "3d"] as const) {
  test(`${renderer} table bar fits 1366x768 with one bot; More opens below; Concede asks in a dialog`, async ({ page }) => {
    test.slow(); // (software WebGL)
    const gameId = await botTable(page, renderer);
    if (renderer === "3d") await expect(page.getByTestId("table-3d")).toBeVisible({ timeout: 30_000 });

    const bar = page.locator(".game-top");
    const [scroll, client] = await bar.evaluate((e) => [e.scrollWidth, e.clientWidth]);
    expect(scroll).toBeLessThanOrEqual(client);
    const inside = async (sel: string) => {
      const b = (await page.locator(sel).boundingBox())!;
      expect(b.width).toBeGreaterThan(40);
      expect(b.x).toBeGreaterThanOrEqual(0);
      expect(b.x + b.width).toBeLessThanOrEqual(1366);
    };
    await inside(".game-title b");
    await expect(page.locator(".bot-speed-label")).toHaveCSS("text-transform", "none"); // "Bot" in sentence case, not tracked caps
    await inside('[data-testid="end-game"]');
    await expect(page.getByTestId("end-game")).toBeVisible();

    const more = page.getByTestId("table-menu");
    await more.click();
    const menu = page.locator(".ctx-menu").first();
    await expect(menu).toBeVisible();
    const [btn, box] = [(await more.boundingBox())!, (await menu.boundingBox())!];
    expect(box.y).toBeGreaterThanOrEqual(btn.y + btn.height);
    expect(box.y + box.height).toBeLessThanOrEqual(768);
    await expect(menu.locator(".ctx-section")).toHaveText(["Game", "Table", "Settings"]);

    await page.getByTestId("concede").click();
    await expect(page.getByTestId("concede-confirm")).toBeVisible();
    await expect(page.getByTestId("concede-no")).toBeFocused();
    await expect(page.getByTestId("concede-flip")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByTestId("concede-confirm")).toHaveCount(0);
    await expect(page.locator(".ctx-menu")).toHaveCount(0);
    await expect(page.locator(".game-screen")).toBeVisible();
    expect(page.url()).toContain(`#/game/${gameId}`);
    const token = (await seatToken(page, gameId))!;
    const seen = (await (await page.request.get(`/api/games/${gameId}/view`, { headers: { "X-Seat-Token": token } })).json()) as { rules: { conceded: string[] } };
    expect(seen.rules.conceded).toEqual([]); // Escape kept playing

    // a table opened from Teach Fyodor's "Try it" leads back there
    await expect(page.locator(".game-top .back-link")).toHaveText("← Play");
    await page.goto(`/#/game/${gameId}?from=teach`);
    await expect(page.locator(".game-top .back-link")).toHaveText("← Teach Fyodor");
    await expect(page.locator(".game-top .back-link")).toHaveAttribute("href", "#/teach");
  });
}
