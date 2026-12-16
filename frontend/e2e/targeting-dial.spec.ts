import { expect, test } from "@playwright/test";
import { saveDecks } from "./helpers";

/** The targeting bar stops short of the turn dial (game-flow-14): a laptop and a desktop screen, the 2D table. */
for (const size of [{ width: 1366, height: 768 }, { width: 1920, height: 1080 }]) {
  test(`the targeting bar does not run under the turn dial at ${size.width}`, async ({ page }) => {
    await page.setViewportSize(size);
    await page.addInitScript(() => {
      localStorage.setItem("fyodor.welcomeDone", "1");
      localStorage.setItem("fyodor.renderer", "2d");
    });
    const decks = await saveDecks(page);
    const res = await page.request.post("/api/games", { data: { name: "Aim", mode: "local", automation: "full", mulligan_rule: "none", first_player: 0,
      players: ["Alice", "Bob"].map((name, i) => ({ name, deck_id: decks[i]!.id })) } });
    const gameId = ((await res.json()) as { game: { id: string } }).game.id;
    // a hand over the maximum: End turn stops at the cleanup discard, a choice made on the targeting bar
    const drew = await page.request.post(`/api/games/${gameId}/actions`, { data: { action: { type: "draw", count: 12 }, as: "p1" } });
    expect(drew.ok(), await drew.text()).toBeTruthy();
    await page.goto(`/#/game/${gameId}`);
    await page.getByTestId("pass-turn").click();
    const bar = page.locator(".tgt-bar");
    await expect(bar).toBeVisible({ timeout: 15_000 });
    const a = (await bar.boundingBox())!;
    const b = (await page.locator(".turn-dial-wrap").boundingBox())!;
    expect(a.x + a.width <= b.x || b.x + b.width <= a.x || a.y + a.height <= b.y || b.y + b.height <= a.y).toBe(true);
  });
}
