import { expect, test, type Page } from "@playwright/test";
import { ALICE_DECK } from "./helpers";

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

test("on a laptop four dealt seats and Add a seat sit above the rail, plates in line; Sandbox's deck has a worded Clear", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.goto("/#/play");
  await closeAll(page);
  const made = await page.request.post("/api/decks", { data: { text: ALICE_DECK, name: "Laptop seats" } });
  expect(made.ok()).toBeTruthy();
  await page.reload();
  await page.getByTestId("decks-dealt").check();
  const add = page.getByRole("button", { name: "Add a seat" });
  await add.click();
  await add.click();
  await expect(page.locator(".pg-seats .pg-seat")).toHaveCount(4);
  const addBox = (await add.boundingBox())!;
  const railBox = (await page.locator(".pg-rail").boundingBox())!;
  expect(addBox.y + addBox.height).toBeLessThanOrEqual(railBox.y);
  const tops = await page.locator(".pg-seats .pg-seat .pg-art").evaluateAll((els) => els.map((e) => Math.round(e.getBoundingClientRect().top)));
  expect(new Set(tops).size).toBe(1);

  await page.getByTestId("format-sandbox").check();
  await page.getByTestId("host-deck").click();
  await page.getByRole("dialog").getByText("Laptop seats").first().click();
  await expect(page.getByTestId("sandbox-seat").getByRole("button", { name: "Clear deck" })).toBeVisible();
});

test("your seat names the deck, not only its commander", async ({ page }) => {
  const ids: string[] = [];
  for (const name of ["Atraxa Counters", "Atraxa Superfriends"]) {
    const r = await page.request.post("/api/decks", { data: { text: ALICE_DECK, name } });
    expect(r.ok()).toBeTruthy();
    ids.push(((await r.json()) as { id: string }).id);
  }
  await page.goto(`/#/play?deck=${ids[0]}`);
  await page.getByTestId("decks-own").check();
  await expect(page.getByLabel("Your seat")).toContainText("Atraxa Counters");
});
