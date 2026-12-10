import { expect, test, type Page } from "@playwright/test";

/** The deck editor: fixing a missing card, checks that lead to their card, Save in reach, card details, the row menu. */
const KARADOR = "Commander\n1 Karador, Ghost Chieftain\nDeck\n1 Lightning Bolt\n1 Cultivate\n1 Another Missing Card\n1 Yet Another Missing Card\n10 Forest\n";

async function openDeck(page: Page, text: string, name = `Editor deck ${Date.now()}`): Promise<string> {
  const made = await page.request.post("/api/decks", { data: { text, name } });
  expect(made.ok()).toBeTruthy();
  const { id } = (await made.json()) as { id: string };
  await page.goto(`/#/decks/${id}`);
  await expect(page.locator(".de-row").first()).toBeVisible();
  return id;
}
const row = (page: Page, name: string) => page.locator(".de-row").filter({ has: page.locator(".de-name", { hasText: new RegExp(`^${name}$`) }) });

test("a missing card is fixed or removed from its own dialog", async ({ page }) => {
  await openDeck(page, KARADOR);
  await row(page, "Another Missing Card").getByTitle("Choose printing").click();
  const fix = page.getByRole("dialog", { name: "Fix “Another Missing Card”" });
  await expect(fix).toBeVisible();
  const search = fix.getByPlaceholder("Find the right card…");
  await expect(search).toBeFocused();
  await search.fill("Sol Ring");
  await fix.locator(".search-results li", { hasText: "Sol Ring" }).first().click();
  await expect(fix).toBeHidden();
  await expect(row(page, "Sol Ring").locator(".de-set")).not.toHaveText("?");
  await expect(page.getByRole("button", { name: "Save changes" })).toBeVisible();

  await row(page, "Yet Another Missing Card").locator(".de-name").click();
  await page.getByRole("dialog", { name: "Fix “Yet Another Missing Card”" }).getByRole("button", { name: "Remove from deck" }).click();
  await expect(row(page, "Yet Another Missing Card")).toHaveCount(0);
});

test("a check leads to its card and goes stale after an edit", async ({ page }) => {
  await openDeck(page, KARADOR);
  const bolt = page.locator(".de-warnings").getByRole("button", { name: /Lightning Bolt/ });
  await expect(bolt).toHaveCount(1);
  await bolt.click();
  await expect(row(page, "Lightning Bolt")).toHaveClass(/added/);
  await expect(row(page, "Lightning Bolt")).toBeInViewport();
  const chip = page.locator(".de-check");
  await expect(chip).not.toContainText("save to refresh");
  await row(page, "Lightning Bolt").getByRole("button", { name: "Remove one" }).click();
  await expect(chip).toContainText("save to refresh");
  await expect(chip).toHaveClass(/stale/);
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(chip).not.toContainText("save to refresh");
});

test("an edit far down a long deck can be saved from where it was made", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 });
  const found = (await (await page.request.get("/api/cards/search?q=t%3Acreature&limit=100")).json()) as { results: { name: string }[] };
  const text = `Deck\n${found.results.map((c) => `1 ${c.name}`).join("\n")}\n30 Forest\n`;
  await openDeck(page, text);
  await expect(page.getByRole("button", { name: "Save changes" })).toHaveCount(0);
  await page.mouse.wheel(0, 1000);
  const last = page.locator(".de-row").nth(30);
  await last.hover();
  await last.getByRole("button", { name: "Add one" }).click();
  const bar = page.getByRole("button", { name: "Save changes" });
  await expect(bar).toBeInViewport();
  await bar.click();
  await expect(bar).toHaveCount(0);
  await expect(page.locator(".de-save")).toHaveText("Saved");
});

test("a row's name opens the card's details without touching the deck", async ({ page }) => {
  await openDeck(page, "Deck\n1 Sol Ring\n1 Opt\n");
  await row(page, "Sol Ring").locator(".de-name").click();
  const details = page.getByRole("dialog", { name: "Sol Ring" });
  await expect(details).toBeVisible();
  await expect(details.getByTestId("card-coverage")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(details).toBeHidden();
  await expect(page.locator(".de-save")).toHaveText("Saved");
  await row(page, "Opt").getByRole("button", { name: "More" }).click();
  await expect(page.getByRole("menuitem", { name: "Card details…" })).toBeVisible();
  await expect(page.getByRole("menuitem", { name: "Make commander" })).toBeVisible();
  await expect(page.getByRole("menuitem", { name: "Add as partner commander" })).toBeVisible();
  await expect(page.getByRole("menuitem", { name: "Move to Commander" })).toHaveCount(0);
  await page.getByRole("menuitem", { name: "Card details…" }).click();
  await expect(page.getByRole("dialog", { name: "Opt" })).toBeVisible();
});

test("a new empty deck starts in the card search", async ({ page }) => {
  await page.goto("/#/decks");
  await page.getByRole("button", { name: "New empty deck" }).click();
  await expect(page.getByPlaceholder("Add a card…")).toBeFocused();
  await expect(page.locator(".de-play")).not.toHaveClass(/brass/);
  await expect(page.locator(".de-play")).toBeDisabled();
  await expect(page.locator(".de-cmdr")).toContainText("add cards, then crown one");
});
