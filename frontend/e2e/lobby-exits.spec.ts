import { expect, test } from "@playwright/test";
import { ALICE_DECK, BOB_DECK, bringDeck, hostLobby, joinLobby, newPlayer } from "./helpers";

test("lobby: the host has a way back and closes the table; a watcher stops watching; one invite plate", async ({ browser }) => {
  const host = await newPlayer(browser);
  const watcher = await newPlayer(browser, true);
  const { gameId, code } = await hostLobby(host.page, { name: "Alice" });

  const back = host.page.getByRole("link", { name: "Back to Play" });
  await expect(back).toHaveText("← Play");
  await expect(back).toHaveAttribute("href", "#/play");

  // one plate for the open seats, no copy button on each seat
  const plate = host.page.locator("section.lobby-invite");
  await expect(plate.getByRole("button", { name: "Copy link" })).toBeVisible();
  await expect(plate).toContainText(`type room code ${code}`);
  await expect(host.page.locator(".os-invite")).toHaveCount(0);
  await plate.getByRole("button", { name: "Make an internet link…" }).click();
  await expect(host.page.locator("#invite-pop")).toBeVisible();
  await host.page.keyboard.press("Escape");
  await expect(host.page.locator("#invite-pop")).toHaveCount(0);

  await watcher.page.goto(`/#/play?code=${code}&watch=1`);
  await expect(watcher.page.getByTestId("lobby")).toBeVisible();
  await expect(watcher.page.getByRole("link", { name: "Back to Play" })).toBeVisible();
  await expect(watcher.page.getByRole("button", { name: "Leave table" })).toHaveCount(0);
  await expect(watcher.page.getByText("To play, press Take this seat on an open seat.")).toBeVisible();
  await watcher.page.getByRole("button", { name: "Stop watching" }).click();
  await expect(watcher.page).toHaveURL(/#\/play$/);

  await host.page.getByRole("button", { name: "Close table" }).click();
  await host.page.getByTestId("confirm-yes").click();
  await expect(host.page).toHaveURL(/#\/play$/);
  expect((await host.page.request.get(`/api/games/${gameId}/lobby`)).status()).toBe(404);

  await host.context.close();
  await watcher.context.close();
});

test("lobby: with every guest ready, one click on Start game readies the host and starts", async ({ browser }) => {
  const host = await newPlayer(browser);
  const guest = await newPlayer(browser, true);
  const { code } = await hostLobby(host.page, { name: "Alice" });
  await joinLobby(guest.page, code, "Bob");
  await bringDeck(host.page, ALICE_DECK);
  await bringDeck(guest.page, BOB_DECK);
  await expect(host.page.getByTestId("start-game")).toBeDisabled();
  await guest.page.getByTestId("ready").click();
  await expect(host.page.getByTestId("start-game")).toBeEnabled();
  await host.page.getByTestId("start-game").click();
  await expect(host.page.locator(".game-screen")).toBeVisible();
  await expect(guest.page.locator(".game-screen")).toBeVisible();
  await host.context.close();
  await guest.context.close();
});
