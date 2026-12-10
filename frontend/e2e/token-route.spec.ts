import { expect, test, type Page } from "@playwright/test";
import { ALICE_DECK, BOB_DECK, menuPath } from "./helpers";

/** A four-seat local table at laptop size, where the seat chips are covered: the felt and the plaques are the way in. */
async function table(page: Page, renderer: "2d" | "3d") {
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.addInitScript((r) => {
    localStorage.setItem("fyodor.renderer", r);
    localStorage.setItem("fyodor.welcomeDone", "1");
    localStorage.setItem("fyodor.profiles", JSON.stringify({ version: 2, active: "t", profiles: [{ id: "t", name: "Alice", avatar: "A", prefs: { ambience: false } }] }));
  }, renderer);
  for (const text of [ALICE_DECK, BOB_DECK]) expect((await page.request.post("/api/decks", { data: { text } })).ok()).toBeTruthy();
  const decks = (await (await page.request.get("/api/decks")).json()) as { id: string }[];
  const res = await page.request.post("/api/games", {
    data: {
      name: "Menus", format: "commander", mode: "local", shuffle: false, first_player: 0, auto_untap: true, mulligan_rule: "none",
      players: ["Alice", "Bob", "Casey", "Jordan"].map((name, i) => ({ name, deck_id: decks[i % decks.length]!.id })),
    },
  });
  expect(res.ok()).toBeTruthy();
  const gameId = ((await res.json()) as { game: { id: string } }).game.id;
  expect((await page.request.post(`/api/games/${gameId}/snapshots`, { data: { name: "Start" } })).ok()).toBeTruthy();
  await page.goto(`/#/game/${gameId}`);
  await expect(page.getByTestId(renderer === "3d" ? "table-3d" : "seat-p2")).toBeVisible({ timeout: 30_000 });
  const intro = page.getByTestId("game-intro");
  if (await intro.isVisible().catch(() => false)) await page.keyboard.press("Escape");
}

for (const renderer of ["2d", "3d"] as const) {
  test(`${renderer} table: the felt and plaque menus, the seat panel and a confirmation over a dialog close as they should`, async ({ page }) => {
    test.slow(); // software WebGL on a CI runner is slow
    await table(page, renderer);

    // the felt's menu: its first row opens the Bag of Extras
    if (renderer === "2d") await page.locator('[data-battlefield][data-drop="p1:battlefield"]').click({ button: "right", position: { x: 12, y: 12 } });
    else await page.mouse.click(683, 384, { button: "right" });
    await expect(page.locator(".ctx-menu .ctx-item").first()).toContainText("Tokens, counters and dice…");
    await menuPath(page, "Tokens, counters and dice…");
    await expect(page.getByTestId("extras-panel")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByTestId("extras-panel")).toHaveCount(0);

    // a plaque's menu: the player's own
    await page.getByTestId("seat-p2").click({ button: "right" });
    await expect(page.locator(".ctx-menu")).toContainText("Set life…");
    await expect(page.locator(".ctx-menu")).toContainText("Becomes the monarch");
    await page.keyboard.press("Escape");
    await expect(page.locator(".ctx-menu")).toHaveCount(0);

    // the seat panel: Escape closes it; a press on another plaque closes it and opens that one
    await page.getByTestId("seat-p2").click();
    await expect(page.locator(".t3d-seat-panel")).toHaveCount(1);
    await page.keyboard.press("Escape");
    await expect(page.locator(".t3d-seat-panel")).toHaveCount(0);
    await page.getByTestId("seat-p2").click();
    await page.getByTestId("seat-p3").click();
    await expect(page.locator(".t3d-seat-panel")).toHaveCount(1);
    await expect(page.getByTestId("seat-p3")).toHaveAttribute("aria-expanded", "true");
    await page.keyboard.press("Escape");

    // a confirmation over the history dialog: Escape closes the confirmation alone
    await page.getByTestId("table-menu").click();
    await menuPath(page, "Snapshots & history…");
    await page.getByTestId("restore-snapshot").click();
    await expect(page.getByTestId("confirm-yes")).toHaveText("Restore");
    await page.keyboard.press("Escape");
    await expect(page.getByTestId("confirm-yes")).toHaveCount(0);
    await expect(page.getByTestId("snapshots")).toBeVisible();
  });
}
