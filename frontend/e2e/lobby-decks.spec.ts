import { expect, test, type Page } from "@playwright/test";
import { ALICE_DECK, BOB_DECK, hostLobby, joinLobby, newPlayer } from "./helpers";

/**
 * The lobby picks decks the way the Play page does: commander-art tiles in Bring a deck's Table decks and in Add bot. A bot's
 * seat lines up with its neighbours (its level switch sits with its buttons, under the art), and Bring a deck keeps one
 * height so its tabs stay under the pointer.
 */
async function libraryDecks(page: Page): Promise<string[]> {
  const names = ["Lobby Tiles Atraxa", "Lobby Tiles Krenko"];
  for (const [i, text] of [ALICE_DECK, BOB_DECK].entries()) {
    const r = await page.request.post("/api/decks", { data: { text, name: names[i] } });
    expect(r.ok()).toBeTruthy();
  }
  return names;
}

test("deck tiles in the lobby and Add bot, a bot's seat in line, a guest sees its level", async ({ page, browser }) => {
  await page.setViewportSize({ width: 1366, height: 768 });
  const names = await libraryDecks(page);
  const { code } = await hostLobby(page, { name: "Alice", automation: "full" });
  const guest = await newPlayer(browser, true);
  try {
    await guest.page.setViewportSize({ width: 1366, height: 768 });
    await guest.page.addInitScript((deck) => {
      localStorage.setItem("fyodor.welcomeDone", "1");
      localStorage.setItem("fyodor.myDecks", JSON.stringify([{ id: "krenko1", name: "Krenko, Mob Boss", body: { name: "Krenko, Mob Boss", text: deck },
        commanders: ["Krenko, Mob Boss"], savedAt: 1 }]));
    }, BOB_DECK);
    await joinLobby(guest.page, code, "Bob");

    // Add bot: the library as tiles
    await page.locator('[data-testid^="add-bot-p"]').first().click();
    const botDecks = page.getByTestId("add-bot-decks");
    await expect(botDecks.locator(".dp-deck", { hasText: names[1]! })).toHaveCount(1);
    await expect(botDecks.locator(".dp-deck .dp-art").first()).toBeVisible();
    await expect(page.locator(".bds-head").first()).toHaveCSS("text-transform", "none");
    await botDecks.locator(".dp-deck", { hasText: names[1]! }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);

    // every seat's art starts at the same height, the bot's too
    await expect(page.locator(".pl-art")).toHaveCount(3);
    const tops = await page.locator(".pl-art").evaluateAll((els) => els.map((e) => e.getBoundingClientRect().top));
    expect(Math.max(...tops) - Math.min(...tops)).toBeLessThanOrEqual(1);
    const botSeat = page.locator('[data-testid^="seat-bot-p"]');
    await expect(botSeat).toHaveText("Bot");
    const botId = ((await botSeat.getAttribute("data-testid")) ?? "").replace("seat-bot-", "");
    await page.getByTestId(`seat-bot-level-${botId}-advanced`).click();
    await expect(guest.page.getByTestId(`seat-bot-${botId}`)).toHaveText("Bot · Advanced");

    // Bring a deck: Table decks are tiles; one seats the deck
    await page.getByTestId("choose-deck").first().click();
    await page.getByRole("tab", { name: "Table decks" }).click();
    const tile = page.getByRole("dialog").locator(".dp-deck", { hasText: names[0]! });
    await expect(tile.locator(".dp-art")).toBeVisible();
    await tile.click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await expect(page.locator('[data-testid^="seat-status-p1"]')).toHaveText(/Ready|Not ready/);

    // My decks: a deck named after its commander says it once
    await guest.page.getByTestId("choose-deck").click();
    await guest.page.getByRole("tab", { name: "My decks", exact: true }).click();
    const row = guest.page.locator(".deck-pick-row", { hasText: "Krenko" });
    expect(((await row.innerText()).match(/Krenko, Mob Boss/g) ?? []).length).toBe(1);
  } finally {
    await guest.context.close();
  }
});

for (const size of [{ width: 1366, height: 768 }, { width: 1920, height: 1080 }]) {
  test(`Bring a deck's tabs stay put at ${size.width}`, async ({ page }) => {
    await page.setViewportSize(size);
    await hostLobby(page, { name: "Alice" });
    await page.getByTestId("choose-deck").click();
    const tabs = page.getByRole("tablist", { name: "Where the deck comes from" });
    const ys = new Set<number>();
    for (const name of ["Table decks", "My decks", "Archidekt", "Paste list", "File"]) {
      await page.getByRole("tab", { name, exact: true }).click();
      ys.add(Math.round((await tabs.boundingBox())!.y));
      if (name === "Paste list") await expect(page.getByTestId("use-deck")).toBeInViewport({ ratio: 1 });
    }
    expect([...ys]).toHaveLength(1);
  });
}
