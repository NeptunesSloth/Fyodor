import { expect, test } from "@playwright/test";
import { keepAll, newPlayer, pngBuffer, startLanGame } from "./helpers";

test("a player brings custom sleeves and a playmat from their own device; everyone sees them", async ({ browser }) => {
  const { host, guest } = await startLanGame(browser);
  const alice = host.page;
  const bob = guest.page;
  await keepAll(alice, bob);

  await bob.getByTestId("table-menu").click();
  await bob.locator(".ctx-menu .ctx-item", { hasText: "Appearance" }).click();
  await expect(bob.getByTestId("appearance")).toBeVisible();
  await expect(bob.getByTestId("mat-save")).toBeDisabled(); // no playmat chosen and none set: nothing to remove
  // Card back → Image…
  await bob.getByTestId("sleeve-file").setInputFiles({ name: "red-sleeves.png", mimeType: "image/png", buffer: pngBuffer(5, 7, [160, 20, 20]) });
  await expect(bob.getByTestId("sleeve-pick")).toHaveCount(1);
  // A disguised file is refused by content
  await bob.getByTestId("mat-file").setInputFiles({ name: "evil.png", mimeType: "image/png", buffer: Buffer.from("<svg onload=alert(1)>") });
  await expect(bob.locator(".toast.error")).toContainText("Only PNG, JPEG and WEBP");
  // Playmat → Image… → use it
  await bob.getByTestId("mat-file").setInputFiles({ name: "felt.png", mimeType: "image/png", buffer: pngBuffer(32, 18, [20, 60, 90]) });
  await bob.getByTestId("mat-save").click();
  await bob.keyboard.press("Escape");

  // Alice's browser: Bob's hand backs wear his sleeves, and his battlefield has his mat
  await expect(alice.locator(".card-back.sleeved").first()).toBeVisible();
  const style = await alice.locator(".card-back.sleeved").first().getAttribute("style");
  expect(style).toContain("/api/assets/");
  await expect(alice.locator(".battlefield .playmat-layer")).toHaveCount(1);

  // Asset manager on the host computer lists both with where they're used
  await alice.goto("/#/assets");
  await expect(alice.getByTestId("asset-item")).toHaveCount(1); // playmats tab
  await expect(alice.getByTestId("asset-item")).toContainText("Bob's playmat");

  await host.context.close();
  await guest.context.close();
});

test("Assets: the kinds nothing reads say so; the sleeve you chose says so, and deleting it puts the default back", async ({ page }) => {
  await page.goto("/#/assets");
  await page.getByRole("button", { name: /^Token art/ }).click();
  await expect(page.locator(".am-note")).toContainText("Nothing at the table uses these yet");

  await page.getByRole("button", { name: /^Card backs/ }).click();
  await page.getByTestId("asset-upload").setInputFiles({ name: "Mine sleeves.png", mimeType: "image/png", buffer: pngBuffer(5, 7, [20, 90, 40]) });
  const tile = page.getByTestId("asset-item").filter({ hasText: "Mine sleeves" });
  await expect(tile).toContainText("Not in use");
  const id = (await tile.locator(".am-img").getAttribute("style"))!.match(/assets\/([^/"]+)/)![1]!;

  await page.goto("/#/settings/profile");
  await page.getByLabel("Preferred sleeves").selectOption({ label: "Mine sleeves" });
  await page.goto("/#/assets");
  await page.getByRole("button", { name: /^Card backs/ }).click();
  await expect(tile).toContainText("Your preferred sleeve");
  await tile.getByRole("button", { name: "Delete" }).click();
  await expect(page.getByTestId("confirm-body")).toContainText("It is your preferred sleeve: new tables will use the default.");
  await page.getByTestId("confirm-yes").click();
  await expect(tile).toHaveCount(0);
  expect(await page.evaluate(() => localStorage.getItem("fyodor.profiles"))).not.toContain(id);
  await page.goto("/#/settings/profile");
  await expect(page.getByLabel("Preferred sleeves")).toHaveValue("");
});

test("Assets on a guest's browser: told up front that only the host changes them, no dead buttons", async ({ browser }) => {
  const { context, page } = await newPlayer(browser, true);
  await page.goto("/#/assets");
  await expect(page.locator(".am-note")).toContainText("Open Fyodor from its launcher on the host computer");
  await expect(page.getByRole("button", { name: "Delete" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: /Add images/ })).toHaveCount(0);
  await expect(page.getByText("Not in use")).toHaveCount(0);
  await context.close();
});

test("Assets: an uploaded playmat is put to use from its own tile", async ({ page }) => {
  await page.goto("/#/assets");
  await page.getByTestId("asset-upload").setInputFiles({ name: "Use me mat.png", mimeType: "image/png", buffer: pngBuffer(32, 18, [30, 70, 50]) });
  const tile = page.getByTestId("asset-item").filter({ hasText: "Use me mat" });
  await tile.getByRole("button", { name: "Use as my playmat" }).click();
  await expect(tile.getByRole("button", { name: "Use as my playmat" })).toBeDisabled();
  await expect(tile).toContainText("Your preferred playmat");
  await page.goto("/#/settings/profile");
  await expect(page.getByLabel("Preferred playmat").locator("option:checked")).toHaveText("Use me mat");
});
