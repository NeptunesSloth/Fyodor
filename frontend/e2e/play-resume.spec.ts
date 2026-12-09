import { expect, test, type Page } from "@playwright/test";

/** Close every table on the shared server (earlier specs leave theirs open). */
async function closeAll(page: Page): Promise<void> {
  for (const g of (await (await page.request.get("/api/games")).json()) as { id: string }[]) {
    expect((await page.request.delete(`/api/games/${g.id}`)).ok()).toBeTruthy();
  }
}

/** Open a lobby from the Play page form under its own name. */
async function openTable(page: Page, name: string): Promise<void> {
  await page.goto("/#/play");
  await page.getByTestId("table-name").fill(name);
  await page.getByTestId("create-game").click();
  await expect(page.getByTestId("lobby")).toBeVisible();
}

test("with no table the Play page starts with the form; a table in progress is offered above it", async ({ page }) => {
  await page.goto("/#/play");
  await closeAll(page);
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: "Play" })).toBeVisible();
  await expect(page.locator(".pg-main h2").first()).toHaveText("Host a game");
  await expect(page.getByRole("heading", { name: "Resume a game" })).toHaveCount(0);
  await expect(page.getByText("Import package…")).toBeVisible();
  await expect(page.getByTestId("create-game")).toHaveText("Open the table");

  await openTable(page, "Resume night");
  await page.goto("/#/play");
  const resume = page.locator(".pg-resume");
  await expect(page.locator(".pg-main h2").first()).toHaveText("Resume a game");
  await expect(resume.locator(".pg-tile").first()).toContainText("Resume night");
  await expect(resume.getByRole("button", { name: "Continue “Resume night”" })).toBeVisible();
  await expect(page.getByTestId("create-game")).toHaveText("Open a new table");
  await expect(page.getByText("Import package…")).toBeVisible();
  await resume.getByRole("link", { name: /^All tables and saved games \(\d+\)$/ }).click();
  await expect(page).toHaveURL(/#\/play\?tab=saves$/);
});

test("?tab=saves draws both lists first, open; Close table asks and then closes", async ({ page }) => {
  await page.goto("/#/play");
  await closeAll(page);
  await openTable(page, "Shelf night");
  await page.goto("/#/play?tab=saves");
  const main = page.locator(".pg-main");
  await expect(main.getByRole("heading", { name: /^Tables in progress/ })).toBeFocused();
  await expect(main.getByRole("heading", { name: /^Saved games/ })).toBeVisible();
  await expect(main.getByText("Import package…")).toBeVisible();
  await expect(page.getByTestId("clear-all-tables")).toBeVisible();
  expect(await page.evaluate(() => window.scrollY)).toBe(0);

  const tile = main.locator(".pg-shelf .pg-tile", { hasText: "Shelf night" });
  await tile.getByRole("button", { name: "Close table" }).click();
  await expect(page.getByTestId("confirm-body")).toContainText("No game is running, so nothing is saved.");
  await page.getByTestId("confirm-yes").click();
  await expect(tile).toHaveCount(0);
  await expect(main.getByText("No table is open.")).toBeVisible();
});

test("the Play title stands where the Decks title stands", async ({ page }) => {
  await page.goto("/#/play");
  const play = await page.getByRole("heading", { level: 1, name: "Play" }).boundingBox();
  await page.goto("/#/decks");
  const decks = await page.getByRole("heading", { level: 1, name: "Decks" }).boundingBox();
  expect(play!.x).toBe(decks!.x);
});
