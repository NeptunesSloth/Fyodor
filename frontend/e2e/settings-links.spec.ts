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
