import { expect, test } from "@playwright/test";
import { keepAll, saveDecks, serverView, startLanGame } from "./helpers";

/** The result panel after a game: what Return to lobby does, and the table given back after the spotlight. */
test("a seated player is told Return to lobby moves the whole table; a seated host gets no second lobby button", async ({ browser }) => {
  const { host, guest, gameId } = await startLanGame(browser);
  await keepAll(host.page, guest.page);
  const alice = ((await serverView(host.page, gameId)) as { viewer: string }).viewer;
  const post = async (page: typeof host.page, path: string, data: Record<string, unknown>) => {
    const token = await page.evaluate((id) => localStorage.getItem(`fyodor.seat.${id}`), gameId);
    const res = await page.request.post(`/api/games/${gameId}/night/${path}`, { data, headers: token ? { "X-Seat-Token": token } : {} });
    expect(res.ok(), await res.text()).toBeTruthy();
  };
  await post(guest.page, "propose", { result_type: "single", winners: [alice] });
  await post(host.page, "answer", { agree: true });
  for (const p of [host.page, guest.page]) {
    await expect(p.getByTestId("night-result")).toBeVisible();
    await expect(p.getByTestId("vote-note")).toHaveText("Rematch needs everyone. Return to lobby takes the whole table back at once.");
  }
  await expect(host.page.getByTestId("vote-lobby")).toBeVisible();
  await expect(host.page.locator(".night-force")).toHaveCount(0);
  if (process.env.SHOT_DIR) await host.page.screenshot({ path: `${process.env.SHOT_DIR}/result-panel-lan.png` }); // (review frames)
  await host.context.close();
  await guest.context.close();
});

test("after the spotlight the 2D table is no longer zoomed on the winner", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.addInitScript(() => {
    localStorage.setItem("fyodor.welcomeDone", "1");
    localStorage.setItem("fyodor.renderer", "2d");
    localStorage.setItem("fyodor.nightScenes", "1");
  });
  const decks = await saveDecks(page);
  const res = await page.request.post("/api/games", { data: { name: "Spot", mode: "local", mulligan_rule: "none",
    players: ["Alice", "Bob"].map((name, i) => ({ name, deck_id: decks[i]!.id })) } });
  const gameId = ((await res.json()) as { game: { id: string } }).game.id;
  await page.goto(`/#/game/${gameId}?viewer=p1`);
  await expect(page.getByTestId("game-intro")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("game-intro")).toHaveCount(0);
  await page.request.post(`/api/games/${gameId}/night/propose`, { data: { result_type: "single", winners: ["p2"], as_player: "p2" } });
  await page.request.post(`/api/games/${gameId}/night/answer`, { data: { agree: true, as_player: "p1" } });
  await expect(page.getByTestId("result-spotlight")).toBeVisible();
  await expect(page.locator(".player-area.focused")).toHaveCount(1); // the spotlight turns to Bob
  await page.getByTestId("result-spotlight").click();
  await expect(page.getByTestId("night-result")).toBeVisible();
  await expect(page.locator(".player-area.focused")).toHaveCount(0);
  expect((await page.locator(".player-area.mine").boundingBox())!.height).toBeGreaterThan(150);
});
