import { expect, test } from "@playwright/test";
import { ALICE_DECK, BOB_DECK, bringDeck, hostLobby, joinLobby, keepAll, newPlayer, saveDecks } from "./helpers";

/** The dial and the seat plaques tell a watcher nothing is theirs, say when the pod is choosing opening hands, and the winner chip leads to End game. */
test("a watcher is nobody's 'you'; the dial says the pod is choosing opening hands", async ({ browser }) => {
  test.setTimeout(120_000);
  const host = await newPlayer(browser);
  const guest = await newPlayer(browser, true);
  const watcher = await newPlayer(browser, true);
  for (const p of [host, guest, watcher]) await p.page.setViewportSize({ width: 1366, height: 768 });
  const { code } = await hostLobby(host.page, { name: "Alice", automation: "full", turnOrder: "pod" });
  await watcher.page.goto(`/#/play?code=${code}&watch=1`);
  await expect(watcher.page.getByTestId("lobby")).toBeVisible();
  await joinLobby(guest.page, code, "Bob");
  await bringDeck(host.page, ALICE_DECK, "Superfriends");
  await bringDeck(guest.page, BOB_DECK, "Goblins");
  await host.page.getByTestId("ready").click();
  await guest.page.getByTestId("ready").click();
  await host.page.getByTestId("start-game").click();
  await expect(host.page.getByTestId("priority-holder")).toHaveText("Opening hands · waiting for 2");
  await expect(watcher.page.locator(".game-screen")).toBeVisible();
  await keepAll(host.page, guest.page);
  const w = watcher.page;
  await expect(w.getByTestId("turn-tracker")).toBeVisible();
  await expect(w.getByTestId("turn-tracker")).not.toContainText("your turn");
  await expect(w.getByTestId("turn-tracker")).toContainText(/Turn 1 · (Alice|Bob)/); // the first player's name, never "your turn"
  const labels = await w.locator(".t3d-seat").evaluateAll((els) => els.map((e) => e.textContent + [...e.querySelectorAll("[aria-label],[title]")].map((x) => `${x.getAttribute("aria-label")} ${x.getAttribute("title")}`).join(" ")));
  expect(labels.length).toBeGreaterThan(0);
  for (const l of labels) expect(l).not.toContain("(you)");
  await expect(w.getByTestId("hand-sort")).toHaveCount(0);
  for (const p of [host, guest, watcher]) await p.context.close();
});

test("the winner chip opens End game until the result is recorded", async ({ page }) => {
  test.setTimeout(90_000);
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.addInitScript(() => {
    localStorage.setItem("fyodor.welcomeDone", "1");
    localStorage.setItem("fyodor.renderer", "2d");
  });
  const decks = await saveDecks(page);
  const res = await page.request.post("/api/games", { data: { name: "Chip", mode: "local", automation: "full", mulligan_rule: "none",
    players: ["Alice", "Bob"].map((name, i) => ({ name, deck_id: decks[i]!.id })) } });
  const gameId = ((await res.json()) as { game: { id: string } }).game.id;
  await page.goto(`/#/game/${gameId}`);
  await expect(page.locator(".game-screen")).toBeVisible();
  const conceded = await page.request.post(`/api/games/${gameId}/actions`, { data: { action: { type: "concede" }, as: "p2" } });
  expect(conceded.ok(), await conceded.text()).toBeTruthy();
  await page.getByTestId("rules-result-later").click();
  const chip = page.getByTestId("winner-chip");
  await expect(chip).toHaveText("Alice wins");
  await chip.click();
  await page.locator(".modal").getByRole("button", { name: "Alice", exact: true }).click();
  await page.getByTestId("confirm-result").click();
  await page.getByTestId("record-result").click();
  await expect(chip).toBeVisible();
  await expect(chip).not.toHaveClass(/winner/);
});
