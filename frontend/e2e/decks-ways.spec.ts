import { expect, test } from "@playwright/test";
import { ALICE_DECK, remoteDevice } from "./helpers";

/** Ways in and out of Decks: a missing deck, the editor's way back, the app's own delete question, and a guest's answer. */
test("an unknown deck address says Deck not found and leads back to Decks", async ({ page }) => {
  await page.goto("/#/decks/no-such-deck");
  await expect(page.getByRole("heading", { name: "Deck not found" })).toBeVisible();
  await page.getByRole("link", { name: "← Decks" }).click();
  await expect(page).toHaveURL(/\/#\/decks$/);
});

test("an open deck has a way back and one h1 that names it", async ({ page }) => {
  const made = await page.request.post("/api/decks", { data: { text: ALICE_DECK, name: "Way back deck" } });
  expect(made.ok()).toBeTruthy();
  const { id } = (await made.json()) as { id: string };
  await page.goto(`/#/decks/${id}`);
  await expect(page.getByRole("link", { name: "← Decks" })).toHaveAttribute("href", "#/decks");
  await expect(page.locator("h1")).toHaveCount(1);
  await expect(page.locator("h1")).toHaveText("Way back deck");
});

test("deleting a deck asks in the app's own dialog", async ({ page }) => {
  const name = `Doomed deck ${Date.now()}`;
  const made = await page.request.post("/api/decks", { data: { text: ALICE_DECK, name } });
  expect(made.ok()).toBeTruthy();
  let native = false;
  page.on("dialog", (d) => { native = true; void d.dismiss(); });
  await page.goto("/#/decks");
  await page.getByRole("button", { name: `More for ${name}` }).click();
  await page.getByRole("menuitem", { name: "Delete…" }).click();
  await expect(page.getByTestId("confirm-yes")).toHaveText("Delete deck");
  await page.getByTestId("confirm-yes").click();
  await expect(page.getByRole("link", { name, exact: true })).toHaveCount(0);
  expect(native).toBe(false);
});

test("a guest's Decks page says where decks live, with no error toast", async ({ browser }) => {
  const context = await browser.newContext(remoteDevice());
  const page = await context.newPage();
  await page.goto("/#/decks");
  await expect(page.getByRole("heading", { name: "Decks live on the host's computer" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Join a game" })).toHaveAttribute("href", "#/play");
  await expect(page.getByRole("button", { name: /Import|New empty deck|Add precons/ })).toHaveCount(0);
  await expect(page.locator(".toast.error")).toHaveCount(0);
  await context.close();
});

test("the shelf says it is ordered by last edit", async ({ page }) => {
  for (const name of ["Order one", "Order two"]) expect((await page.request.post("/api/decks", { data: { text: ALICE_DECK, name } })).ok()).toBeTruthy();
  await page.goto("/#/decks");
  await expect(page.locator(".dk-count")).toContainText("last edited first");
});

test("an import preview of a plain list shows no zero as a success", async ({ page }) => {
  expect((await page.request.post("/api/decks", { data: { text: ALICE_DECK, name: "Import neighbour" } })).ok()).toBeTruthy();
  await page.goto("/#/decks");
  await page.getByRole("button", { name: "Import a deck" }).click();
  await page.getByRole("button", { name: "Moxfield · MTGGoldfish · plain text" }).click();
  await page.getByRole("textbox", { name: "Deck list" }).fill("1 Sol Ring\n1 Opt\n");
  await expect(page.locator(".imp-stats")).toContainText("2 cards detected");
  await expect(page.locator(".imp-stats")).not.toContainText("exact printing");
});
