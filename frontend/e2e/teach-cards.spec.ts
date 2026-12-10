import { expect, test, type Page } from "@playwright/test";

const h1Left = async (page: Page, hash: string) => {
  await page.goto(`/${hash}`);
  const h1 = page.locator(".page .page-head h1");
  await expect(h1).toBeVisible();
  return (await h1.boundingBox())!.x;
};

/** A keyword Fyodor understands: Enters, then Mill cards. */
async function teachMill(page: Page, name: string) {
  await page.goto("/#/teach");
  await page.getByTestId("teach-name").fill(name);
  await page.getByRole("button", { name: "Enters", exact: true }).click();
  await page.getByRole("button", { name: "Mill cards", exact: true }).click();
  await expect(page.getByTestId("teach-verdict")).toHaveText(/Fyodor understands/, { timeout: 20_000 });
}

test("Teach Fyodor is a top-level page: no back arrow, its title where the Cards title is", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 });
  const cards = await h1Left(page, "#/cards");
  await expect(page.locator(".card-browser .page-head .page-sub")).toContainText("Every card Fyodor knows");
  const teach = await h1Left(page, "#/teach");
  expect(teach).toBe(cards);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Teach Fyodor");
  await expect(page.locator(".teach-page .t-back")).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Back to Cards" })).toHaveCount(0);
});

test("Try it opens a table marked as come from Teach Fyodor", async ({ page }) => {
  await teachMill(page, "Plunge");
  await page.getByTestId("teach-try").click();
  await page.waitForURL(/#\/game\/[^?]+\?from=teach$/, { timeout: 30_000 });
});

test("forgetting a taught keyword asks in the app's own dialog", async ({ page }) => {
  let native = false;
  page.on("dialog", (d) => { native = true; void d.dismiss(); });
  await teachMill(page, "Wade");
  await page.getByTestId("teach-save").click();
  const row = page.locator(".t-rows li", { hasText: "Wade" });
  await expect(row).toHaveCount(1);
  await row.getByRole("button", { name: "Delete" }).click();
  await expect(page.getByTestId("confirm-body")).toHaveText("Games in progress keep it.");
  await page.getByTestId("confirm-yes").click();
  await expect(row).toHaveCount(0);
  expect(native).toBe(false);
});

test("Cards keeps the search in the address: Back closes an open card, a reload keeps the search", async ({ page }) => {
  await page.goto("/#/decks");
  await page.goto("/#/cards");
  const search = page.getByPlaceholder("Search cards…");
  await search.fill("forest");
  await expect(page).toHaveURL(/#\/cards\?q=forest$/);
  await page.locator(".grid-card").first().click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await expect(page).toHaveURL(/#\/cards\?q=forest&card=/);
  await page.goBack();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page).toHaveURL(/#\/cards\?q=forest$/);
  await expect(search).toHaveValue("forest");
  await page.locator(".grid-card").first().click(); // Close goes back too: no dead step left behind
  await page.getByRole("dialog").getByRole("button", { name: "Close" }).click();
  await expect(page).toHaveURL(/#\/cards\?q=forest$/);
  await page.reload();
  await expect(page.getByPlaceholder("Search cards…")).toHaveValue("forest");
  await expect(page.locator(".cb-count")).toContainText("for “forest”");
  await page.goBack();
  await expect(page).toHaveURL(/#\/decks$/);
});
