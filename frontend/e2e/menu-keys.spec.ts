import { expect, test } from "@playwright/test";
import { saveDecks } from "./helpers";

/** The table's More menu from the keyboard: opens below its button with the first row focused, arrows move, Escape gives focus back. */
test("More menu: Enter opens it, arrows move and open Views, Escape closes it and focus is back on More", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.addInitScript(() => localStorage.setItem("fyodor.welcomeDone", "1"));
  const decks = await saveDecks(page);
  const res = await page.request.post("/api/games", { data: { name: "Keys", mode: "local", shuffle: false, first_player: 0,
    mulligan_rule: "none", players: [{ name: "Alice", deck_id: decks[0]!.id }, { name: "Bob", deck_id: decks[1]!.id }] } });
  const gameId = ((await res.json()) as { game: { id: string } }).game.id;
  await page.goto(`/#/game/${gameId}`);

  const more = page.getByTestId("table-menu");
  await more.focus();
  await page.keyboard.press("Enter");
  const top = page.locator(".ctx-menu:not(.ctx-sub) > .ctx-rows > .ctx-item-wrap > .ctx-item");
  await expect(top.first()).toBeFocused();
  const [btn, menu] = await Promise.all([more.boundingBox(), page.locator(".ctx-menu").first().boundingBox()]);
  expect(menu!.y).toBeGreaterThanOrEqual(btn!.y + btn!.height); // below its button, not at the window's corner

  await page.keyboard.press("ArrowDown");
  await expect(top.nth(1)).toBeFocused();
  await page.keyboard.press("ArrowUp");
  await page.keyboard.press("ArrowUp"); // wraps to the last row
  await expect(top.last()).toBeFocused();

  const views = top.filter({ hasText: /^Views/ });
  await views.focus();
  await expect(views).toHaveAttribute("aria-expanded", "false");
  await page.keyboard.press("ArrowRight");
  await expect(views).toHaveAttribute("aria-expanded", "true");
  await expect(page.locator(".ctx-sub .ctx-item").first()).toBeFocused();
  await page.keyboard.press("ArrowLeft");
  await expect(page.locator(".ctx-sub")).toHaveCount(0);
  await expect(views).toBeFocused();

  await page.keyboard.press("Escape");
  await expect(page.locator(".ctx-menu")).toHaveCount(0);
  await expect(more).toBeFocused();
});
