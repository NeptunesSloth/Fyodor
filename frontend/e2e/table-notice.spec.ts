import { expect, test } from "@playwright/test";
import { hostLobby, joinLobby, newPlayer } from "./helpers";

test("a closed, missing or refusing table shows one notice with a way back to Play", async ({ browser }) => {
  const host = await newPlayer(browser);
  const guest = await newPlayer(browser, true);
  const { gameId, code } = await hostLobby(host.page, { name: "Alice" });
  const name = (await host.page.locator("h1").first().textContent())!.trim();
  await expect(host.page).toHaveTitle(`${name} · Fyodor`);
  await joinLobby(guest.page, code, "Bob");

  // The host closes the table: the seated guest is told so, with a way on, and focus lands on the heading.
  const token = await host.page.evaluate((id) => localStorage.getItem(`fyodor.seat.${id}`), gameId);
  expect((await host.page.request.delete(`/api/games/${gameId}`, { headers: token ? { "X-Seat-Token": token } : {} })).ok()).toBeTruthy();
  const heading = guest.page.getByRole("heading", { name: "Can't open this table" });
  await expect(heading).toBeVisible();
  await expect(heading).toBeFocused();
  await expect(guest.page.getByText("The host closed this game.")).toBeVisible();
  await expect(guest.page.getByTestId("lobby")).toHaveCount(0);
  await guest.page.getByRole("link", { name: "Back to Play" }).last().click(); // (the first is "← Play", named the same)
  await expect(guest.page).toHaveURL(/\/#\/play$/);

  // An address for a table that does not exist: the notice, not a blank page; no code stored, so ask the host.
  await guest.page.goto("/#/game/no-such-table");
  await expect(guest.page.getByRole("heading", { name: "Can't open this table" })).toBeVisible();
  await expect(guest.page.getByText("Your seat is no longer valid here. Join again.")).toBeVisible();
  await expect(guest.page.getByText("Ask the host for the room code or a new link.")).toBeVisible();
  await expect(guest.page.getByRole("button", { name: "Join again" })).toHaveCount(0);

  // After the notice, opening another table shows no notice.
  const next = await hostLobby(host.page, { name: "Alice" });
  await host.page.goto("/#/game/no-such-table");
  await expect(host.page.getByRole("heading", { name: "Can't open this table" })).toBeVisible();
  await host.page.goto(`/#/game/${next.gameId}`);
  await expect(host.page.getByTestId("lobby")).toBeVisible();
  await expect(host.page.getByRole("heading", { name: "Can't open this table" })).toHaveCount(0);

  // A refused seat where this browser kept the room code: Join again forgets the token and opens the join form.
  await guest.page.goto("/#/play");
  await guest.page.evaluate(({ id, c }) => { localStorage.setItem(`fyodor.seat.${id}`, "spoiled"); localStorage.setItem(`fyodor.invite-code.${id}`, c); }, { id: next.gameId, c: next.code });
  await guest.page.goto(`/#/game/${next.gameId}`);
  await guest.page.getByRole("button", { name: "Join again" }).click();
  // (this browser's profile has no name yet, so the join link fills the code in and asks for one)
  await expect(guest.page.getByTestId("join-code")).toHaveValue(next.code);
  await expect(guest.page.getByTestId("join-name")).toBeFocused();
  expect(await guest.page.evaluate((id) => localStorage.getItem(`fyodor.seat.${id}`), next.gameId)).toBeNull();

  await host.context.close();
  await guest.context.close();
});
