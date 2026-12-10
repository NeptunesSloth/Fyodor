import { expect, test, type Page } from "@playwright/test";
import { ALICE_DECK, BOB_DECK, BOB_SECRETS, bringDeck, hostLobby, joinLobby, keepAll, newPlayer, saveDecks, seatToken, serverView, startLanGame } from "./helpers";

test("Commander London: simultaneous decisions, exact bottom selection, private bottoms", async ({ browser }) => {
  const { host, guest, gameId, hostTraffic } = await startLanGame(browser);
  const alice = host.page;
  const bob = guest.page;
  await expect(alice.getByTestId("mulligan")).toBeVisible();
  await expect(bob.getByTestId("mulligan")).toBeVisible();
  await expect(alice.getByTestId("mull-card")).toHaveCount(7);

  // Bob mulligans three times (the first is free): he will keep 7 and bottom exactly 2.
  for (let i = 1; i <= 3; i++) {
    await bob.getByTestId("mull-take").click();
    await expect(bob.getByTestId("mulligan")).toContainText(`Mulligan #${i}`);
  }
  await expect(alice.getByTestId("mull-seat-p2")).toContainText("Deciding · 3 mulligans");
  // he picks exactly 2 for the bottom, then keeps: one step
  await expect(bob.getByTestId("mull-keep")).toBeDisabled();
  await bob.getByTestId("mull-card").nth(0).click();
  await expect(bob.getByTestId("mull-keep")).toBeDisabled();
  await bob.getByTestId("mull-card").nth(1).click();
  await bob.getByTestId("mull-card").nth(2).click(); // a third pick: not exact
  await expect(bob.getByTestId("mull-keep")).toBeDisabled();
  await bob.getByTestId("mull-card").nth(2).click();
  await expect(bob.getByTestId("mull-keep")).toHaveText("Keep 5, bottom 2");
  await bob.getByTestId("mull-keep").click();
  await expect(bob.getByTestId("mulligan")).toContainText("You kept 5 cards");
  await expect(alice.getByTestId("mull-seat-p2")).toContainText("Kept 5");

  // Alice keeps her 7: the pregame ends for both.
  await alice.getByTestId("mull-keep").click();
  await expect(alice.getByTestId("mulligan")).toHaveCount(0);
  await expect(bob.getByTestId("mulligan")).toHaveCount(0);

  const aliceView = await serverView(alice, gameId);
  const log = JSON.stringify(aliceView.log);
  expect(log).toContain("kept 7 and put 2 cards on the bottom");
  expect(log).toContain("Everyone has kept");
  const bobPlayer = (aliceView.players as { id: string; hand_count: number; mulligans: number }[]).find((p) => p.id === "p2")!;
  expect(bobPlayer.hand_count).toBe(5);
  expect(bobPlayer.mulligans).toBe(3);
  // Nothing Alice's browser ever received names a card from Bob's hands or bottoms.
  for (const name of BOB_SECRETS) expect(hostTraffic.text()).not.toContain(name);

  await host.context.close();
  await guest.context.close();
});

test("host override starts the game while someone is still deciding", async ({ browser }) => {
  const { host, guest } = await startLanGame(browser);
  await expect(guest.page.getByTestId("mulligan-override")).toHaveCount(0); // guests can't
  await host.page.getByTestId("mulligan-override").click();
  await host.page.getByTestId("confirm-yes").click();
  await expect(host.page.getByTestId("mulligan")).toHaveCount(0);
  await expect(guest.page.getByTestId("mulligan")).toHaveCount(0);
  await host.context.close();
  await guest.context.close();
});

/** A hot-seat table made through the API: `n` players, opening hands on. */
async function hotSeat(page: Page, opts: { n?: number; format?: "commander" | "sandbox"; scenes?: boolean } = {}): Promise<string> {
  await page.addInitScript((scenes) => {
    localStorage.setItem("fyodor.welcomeDone", "1");
    localStorage.setItem("fyodor.renderer", "2d");
    if (scenes) localStorage.setItem("fyodor.nightScenes", "1");
  }, !!opts.scenes);
  const decks = await saveDecks(page);
  const res = await page.request.post("/api/games", { data: { name: "Hands", format: opts.format ?? "commander", mode: "local", mulligan_rule: "commander_london",
    players: ["Alice", "Bob", "Cara"].slice(0, opts.n ?? 2).map((name, i) => ({ name, deck_id: decks[i % 2]!.id })) } });
  expect(res.ok(), await res.text()).toBeTruthy();
  const gameId = ((await res.json()) as { game: { id: string } }).game.id;
  await page.goto(`/#/game/${gameId}`);
  return gameId;
}

test("opening hand: hidden under the intro without losing Keep's focus, a real dialog, and open again in the next game", async ({ page }) => {
  test.setTimeout(120_000);
  const gameId = await hotSeat(page, { scenes: true });
  const panel = page.getByTestId("mulligan");
  await expect(page.getByTestId("game-intro")).toBeVisible();
  await expect(panel).toHaveCSS("opacity", "0"); // the intro never plays over the panel
  await expect(page.getByTestId("game-intro")).toHaveCount(0, { timeout: 15_000 }); // (it ends on its own)
  await expect(panel).toHaveCSS("opacity", "1");
  await expect(page.getByTestId("mull-keep")).toBeFocused();

  // a dialog: named, Tab stays inside, Escape folds it to the pill
  const dialog = page.getByRole("dialog", { name: "Opening hand" });
  await expect(dialog).toBeVisible();
  for (let i = 0; i < 20; i++) {
    await page.keyboard.press("Tab");
    expect(await dialog.evaluate((el) => el.contains(document.activeElement))).toBe(true);
  }
  // the same steel surface as every dialog (Start now asks in one)
  const surface = await dialog.evaluate((el) => getComputedStyle(el).backgroundImage);
  await page.getByTestId("mulligan-override").click();
  expect(await page.locator(".modal").evaluate((el) => getComputedStyle(el).backgroundImage)).toBe(surface);
  await page.getByRole("button", { name: "Cancel" }).click();
  await page.getByTestId("mull-keep").focus();
  await page.keyboard.press("Escape");
  await expect(panel).toHaveCount(0);
  await expect(page.getByTestId("mulligan-reopen")).toBeVisible();

  // hidden in game 1 is not hidden in game 2
  for (const as of ["p1", "p2"]) await page.request.post(`/api/games/${gameId}/actions`, { data: { action: { type: "mulligan_keep" }, as } });
  await page.request.post(`/api/games/${gameId}/night/propose`, { data: { result_type: "single", winners: ["p1"], as_player: "p1" } });
  await page.request.post(`/api/games/${gameId}/night/answer`, { data: { agree: true, as_player: "p2" } });
  for (const as of ["p1", "p2"]) await page.request.post(`/api/games/${gameId}/night/vote`, { data: { choice: "rematch", as_player: as } });
  await expect(page.getByTestId("game-intro")).toContainText("Game 2");
  await page.keyboard.press("Escape");
  await expect(panel).toBeVisible();
  await expect(page.getByTestId("mulligan-reopen")).toHaveCount(0);
});

test("a solo Sandbox hand: no 'everyone decides', and the first-game guide waits until the hand is kept", async ({ page }) => {
  await hotSeat(page, { n: 1, format: "sandbox" });
  await expect(page.getByTestId("mulligan")).toBeVisible();
  await expect(page.getByTestId("mulligan-override")).toHaveCount(0);
  await expect(page.getByTestId("first-game-guide")).toHaveCount(0);
  await page.getByTestId("mull-keep").click();
  await expect(page.getByTestId("first-game-guide")).toBeVisible();
});

test("a watcher starts on the opening-hands pill, is nobody's 'you', and is not offered the first-game guide", async ({ browser }) => {
  test.setTimeout(120_000);
  const host = await newPlayer(browser);
  const guest = await newPlayer(browser, true);
  const watcher = await newPlayer(browser, true);
  const { gameId, code } = await hostLobby(host.page, { name: "Alice" });
  const token = await seatToken(host.page, gameId);
  expect((await host.page.request.post(`/api/games/${gameId}/lobby/settings`, { data: { format: "sandbox" }, headers: { "X-Seat-Token": token! } })).ok()).toBeTruthy();
  await watcher.page.goto(`/#/play?code=${code}&watch=1`);
  await expect(watcher.page.getByTestId("lobby")).toBeVisible();
  await joinLobby(guest.page, code, "Bob");
  await bringDeck(host.page, ALICE_DECK, "Superfriends");
  await bringDeck(guest.page, BOB_DECK, "Goblins");
  await host.page.getByTestId("ready").click();
  await guest.page.getByTestId("ready").click();
  await host.page.getByTestId("start-game").click();
  await expect(watcher.page.locator(".game-screen")).toBeVisible();
  await expect(watcher.page.getByTestId("mulligan-reopen")).toBeVisible();
  await expect(watcher.page.getByTestId("mulligan")).toHaveCount(0);
  await watcher.page.getByTestId("mulligan-reopen").click();
  await expect(watcher.page.getByTestId("mulligan")).not.toContainText("(you)");
  await keepAll(host.page, guest.page);
  await expect(host.page.getByTestId("first-game-guide")).toBeVisible(); // a seated player is offered it
  await expect(watcher.page.getByTestId("first-game-guide")).toHaveCount(0);
  for (const p of [host, guest, watcher]) await p.context.close();
});
