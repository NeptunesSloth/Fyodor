import { expect, test, type Page } from "@playwright/test";
import { newPlayer } from "./helpers";

const skipWelcome = (page: Page) => page.addInitScript(() => localStorage.setItem("fyodor.welcomeDone", "1"));

test("the host's Home reaches every page, and Resume a game opens the saved games", async ({ page }) => {
  await skipWelcome(page);
  await page.goto("/#/");
  const tiles = page.locator(".home-minor a");
  await expect(tiles).toHaveText(["Decks", "Cards", "Pod stats", "Settings"]);
  await expect(page.getByTestId("menu-cards")).toHaveAttribute("href", "#/cards");
  await expect(page.getByRole("link", { name: "Teach Fyodor" })).toHaveAttribute("href", "#/teach");
  const assets = page.getByRole("link", { name: "Assets" });
  await expect(assets).toHaveAttribute("href", "#/assets");
  await expect(assets).toHaveAttribute("title", "Sleeves, playmats and table images");
  await page.getByTestId("menu-resume").click();
  await expect(page).toHaveURL(/\/#\/play\?tab=saves$/);
});

test("the Welcome panel keeps Tab inside it, and Escape closes it", async ({ page }) => {
  await page.goto("/#/");
  const welcome = page.getByTestId("welcome");
  await expect(welcome).toBeVisible();
  await expect(page.getByTestId("menu-lan")).toBeVisible();
  for (let i = 0; i < 12; i++) {
    await page.keyboard.press("Tab");
    // (past the last control focus leaves for the browser itself, then comes back to the panel)
    const at = await page.evaluate(() => { const a = document.activeElement; return a === document.body || !a ? "body" : a.closest("[data-testid=welcome]") ? "welcome" : a.outerHTML.slice(0, 120); });
    expect(["welcome", "body"]).toContain(at);
  }
  await page.keyboard.press("Escape");
  await expect(welcome).toHaveCount(0);
  await page.getByTestId("menu-lan").focus();
  await expect(page.getByTestId("menu-lan")).toBeFocused();
});

test("a guest's Home has no Decks tile, says when there is nothing to resume, and the Welcome sends decks to the lobby", async ({ browser }) => {
  const guest = await newPlayer(browser, true);
  const page = guest.page;
  await page.goto("/#/");
  await expect(page.getByTestId("menu-lan")).toContainText("Join a game");
  await expect(page.getByTestId("welcome")).toContainText("Bring a deck: choose or paste it when you take your seat in the lobby.");
  await expect(page.getByTestId("welcome").getByRole("link", { name: /Import a list/ })).toHaveCount(0);
  await page.keyboard.press("Escape");
  await expect(page.locator(".home-minor a")).toHaveText(["Cards", "Pod stats", "Settings"]);
  await expect(page.getByTestId("menu-decks")).toHaveCount(0);
  await expect(page.getByTestId("menu-resume")).toContainText("Nothing to resume yet");
  await expect(page.getByTestId("menu-resume")).toHaveAttribute("href", "#/play?tab=saves");
  await guest.context.close();
});
