import { expect, test } from "@playwright/test";
import { hostTable, menuPath } from "./helpers";

test("Settings links to Assets: in place on the page, in a new tab from a table", async ({ page }) => {
  await page.goto("/#/settings");
  await page.locator(".st-row").getByRole("link", { name: "Assets" }).click();
  await expect(page).toHaveURL(/#\/assets$/);

  await hostTable(page, { players: 1, mulligan: "none" });
  await page.getByTestId("table-menu").click();
  await menuPath(page, "Settings…");
  await expect(page.locator(".modal .st-row").getByRole("link", { name: "Assets" })).toHaveAttribute("target", "_blank");
});

test("Assets' note links to Settings → Profile and lands on that section", async ({ page }) => {
  await page.goto("/#/assets");
  await page.locator(".am-note").getByRole("link", { name: "Settings → Profile" }).click();
  await expect(page).toHaveURL(/#\/settings\/profile$/);
  await expect(page.locator("#st-profile-title")).toBeInViewport();
});

test("deleting a profile asks in the app's own dialog, and Cancel keeps it", async ({ page }) => {
  await page.goto("/#/settings");
  await page.getByRole("button", { name: "New profile" }).click();
  await page.locator(".st-danger", { hasText: "Delete" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText("Delete profile");
  await dialog.getByRole("button", { name: "Cancel" }).click();
  await expect(dialog).toHaveCount(0);
  await expect(page.locator(".st-danger", { hasText: "Delete" })).toBeVisible(); // (shown only while there are two profiles)
});

test("Settings: the address opens a section, host sections are marked, keys come in groups, every on/off is a switch", async ({ page }) => {
  await page.goto("/#/settings/profile");
  await expect(page.locator("#st-profile-title")).toBeInViewport();

  await page.goto("/#/settings");
  const index = page.locator(".st-index li");
  await expect(index.filter({ hasText: "Card database" })).toBeVisible();
  const words = (await index.allTextContents()).map((t) => t.trim());
  const at = words.indexOf("On the host computer");
  expect(at).toBe(words.indexOf("Keys") + 2); // (the "saved in this browser" note sits between)
  expect(words[at + 1]).toBe("Card database");
  await expect(page.getByRole("heading", { name: "On the host computer" })).toBeVisible();

  await expect(page.locator("#st-keys .st-keys")).toHaveCount(4);
  await expect(page.locator("#st-keys .st-keys-head")).toHaveText(["Turn", "Cards", "Table", "View"]);

  const keepArt = page.getByTestId("keep-art");
  await expect(keepArt).toHaveAttribute("role", "switch");
  await expect(page.locator(".st-switch > [data-testid=keep-art]")).toHaveCount(1);
  const was = await keepArt.isChecked();
  await keepArt.click();
  await expect(keepArt).toBeChecked({ checked: !was });
  await keepArt.click();
  await expect(keepArt).toBeChecked({ checked: was });

  // Deck sharing names the Decks page as a link: in place here, a new tab from the table
  const share = page.getByTestId("share-decks-toggle");
  if (!(await share.isChecked())) await share.click();
  await expect(page.getByTestId("share-decks").getByRole("link", { name: "Decks page" })).toHaveAttribute("href", "#/decks");
  await expect(page.getByTestId("share-decks").getByRole("link", { name: "Decks page" })).not.toHaveAttribute("target", "_blank");
  await hostTable(page, { players: 1, mulligan: "none" });
  await page.getByTestId("table-menu").click();
  await menuPath(page, "Settings…");
  await expect(page.locator(".modal [data-testid=share-decks]").getByRole("link", { name: "Decks page" })).toHaveAttribute("target", "_blank");
  await page.locator(".modal [data-testid=share-decks-toggle]").click(); // (off again for the other tests)
  await expect(page.locator(".modal [data-testid=share-decks-toggle]")).not.toBeChecked();
});
