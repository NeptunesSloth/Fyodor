import { expect, test } from "@playwright/test";

test("four-player game: end game, record the winner, pod stats, correct the winner", async ({ page }) => {
  const names = ["Jonathan", "Mike", "Alex", "Chris"];
  const created = await page.request.post("/api/games", {
    data: { name: "Friday pod", mode: "local", players: names.map((name) => ({ name })) },
  });
  expect(created.ok()).toBeTruthy();
  const gameId = ((await created.json()) as { game: { id: string } }).game.id;
  const statsBefore = (await (await page.request.get("/api/pod/players")).json()) as { name: string }[];

  await page.goto(`/#/game/${gameId}`);
  await expect(page.locator(".game-screen")).toBeVisible();
  await page.getByTestId("end-game").click();
  await expect(page.getByTestId("confirm-result")).toBeDisabled(); // a winner must be chosen
  await expect(page.getByTestId("confirm-result")).toHaveText("Review result"); // it opens the summary; Record result saves
  await page.getByTestId("winner-p2").click(); // Mike
  await page.getByTestId("result-notes").fill("Mike killed everyone with 84 Goblins.");
  await page.getByTestId("confirm-result").click();
  await expect(page.getByTestId("result-confirm")).toContainText("Winner: Mike");
  await expect(page.getByTestId("result-confirm")).toContainText("Players: Jonathan, Mike, Alex, Chris");
  await page.getByTestId("record-result").click();
  // Recorded: the dialog closes and a toast says so, with the post-game panel in reach; "Result ✓" shows the summary again.
  await expect(page.locator(".toast", { hasText: /Result recorded: game #\d+, Mike won\./ })).toBeVisible();
  await expect(page.locator(".modal-backdrop")).toHaveCount(0);
  await expect(page.getByTestId("night-result")).toContainText("Mike wins");
  await expect(page.getByTestId("end-game")).toHaveText("Result ✓");
  await page.getByTestId("end-game").click();
  await expect(page.getByTestId("result-recorded")).toContainText("Mike");

  await page.goto("/#/stats");
  const row = (name: string) => page.getByTestId(`pod-row-${name}`);
  const cells = async (name: string) => (await row(name).locator("td").allTextContents()).slice(1);
  expect(statsBefore.filter((p) => names.includes(p.name))).toEqual([]); // other tests may have recorded games
  await expect.poll(() => cells("Mike")).toEqual(["1", "1", "0", "0", "100%"]); // (the table renders after the page: poll, don't read once)
  for (const n of ["Jonathan", "Alex", "Chris"]) expect(await cells(n)).toEqual(["1", "0", "1", "0", "0%"]);
  const game = page.getByTestId("pod-game").filter({ hasText: "Jonathan" }); // other tests record games too
  await expect(game).toContainText("84 Goblins");

  // Somebody clicked the wrong person: correct it.
  await game.getByTestId("edit-result").click();
  await page.getByTestId("winner-p3").click(); // Alex
  await page.getByTestId("save-result").click();
  await expect(game).toContainText("Winner: Alex");
  await expect.poll(() => cells("Alex")).toEqual(["1", "1", "0", "0", "100%"]);
  expect(await cells("Mike")).toEqual(["1", "0", "1", "0", "0%"]);

  // Player history
  await row("Alex").click();
  await expect(page.getByTestId("pod-player")).toContainText("Games played: 1");
  await expect(page.getByTestId("pod-player")).toContainText("Won");

  // the page's own spacing wins over its reset; a wrapped line of facts starts without a separator
  const css = (sel: string, prop: string) => page.locator(sel).first().evaluate((e, p) => getComputedStyle(e).getPropertyValue(p), prop);
  expect(await css(".ps-line", "margin-top")).toBe("6px");
  expect(await css(".ps-line", "clip-path")).toBe("inset(0px 0px 0px 11px)");
  expect(await css(".ps-line > :first-child", "border-left-width")).toBe("1px");
  await game.locator(".final-board > summary").click();
  expect(await css(".pod-stats .fb-zones", "margin-top")).toBe("5px");
});
