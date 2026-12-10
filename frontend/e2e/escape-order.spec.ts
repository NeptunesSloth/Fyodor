import { expect, test } from "@playwright/test";
import { ALICE_DECK, BOB_DECK, playFromHand } from "./helpers";

/** One Escape undoes one thing: the newest menu first, then the selection, then a Look at an opponent's board (2D table). */
test("Escape closes the menu, then clears the selection, then leaves Look", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.addInitScript(() => {
    localStorage.setItem("fyodor.renderer", "2d");
    localStorage.setItem("fyodor.welcomeDone", "1");
    localStorage.setItem("fyodor.tips.seen", JSON.stringify(["off"]));
  });
  for (const text of [ALICE_DECK, BOB_DECK]) expect((await page.request.post("/api/decks", { data: { text } })).ok()).toBeTruthy();
  const decks = (await (await page.request.get("/api/decks")).json()) as { id: string }[];
  const res = await page.request.post("/api/games", {
    data: {
      name: "Escape", format: "commander", mode: "local", shuffle: false, first_player: 0, mulligan_rule: "none", automation: "off",
      players: ["Alice", "Bob", "Casey", "Jordan"].map((name, i) => ({ name, deck_id: decks[i % decks.length]!.id })),
    },
  });
  expect(res.ok()).toBeTruthy();
  const gameId = ((await res.json()) as { game: { id: string } }).game.id;
  await page.goto(`/#/game/${gameId}`);
  await expect(page.getByTestId("seat-p2")).toBeVisible({ timeout: 30_000 });
  const intro = page.getByTestId("game-intro");
  if (await intro.isVisible().catch(() => false)) await page.keyboard.press("Escape");

  await page.keyboard.press("d"); // (a manual table deals no hand)
  await expect(page.locator("main.table > .hand .hand-card")).toHaveCount(1);
  const card = page.locator(`.table-card[data-card-id="${await playFromHand(page)}"]`);
  await card.click();
  await expect(card).toHaveClass(/selected/);

  await page.getByTestId("table-menu").click();
  await expect(page.locator(".ctx-menu")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.locator(".ctx-menu")).toHaveCount(0);
  await expect(card).toHaveClass(/selected/); // the menu took that press
  await page.keyboard.press("Escape");
  await expect(card).not.toHaveClass(/selected/);

  await page.getByTestId("look-p2").click();
  await expect(page.locator(".opponents")).toHaveClass(/focused/);
  await page.keyboard.press("Escape");
  await expect(page.locator(".opponents")).not.toHaveClass(/focused/);
});
