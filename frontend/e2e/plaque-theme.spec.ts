import { expect, test, type Browser } from "@playwright/test";
import { saveDecks } from "./helpers";

/** The seat plaques and the dial's pass button follow the table theme, in sentence case. */
async function look(browser: Browser, plane: string) {
  const context = await browser.newContext({ viewport: { width: 1366, height: 768 } });
  const page = await context.newPage();
  await page.addInitScript((p) => {
    localStorage.setItem("fyodor.welcomeDone", "1");
    localStorage.setItem("fyodor.renderer", "2d");
    localStorage.setItem("fyodor.profiles", JSON.stringify({ version: 2, active: "t", profiles: [{ id: "t", name: "Alice", avatar: "A", prefs: { ambience: false, plane: p } }] }));
  }, plane);
  const decks = await saveDecks(page);
  const res = await page.request.post("/api/games", { data: { name: "Theme", mode: "local", mulligan_rule: "none", automation: "full",
    players: ["Alice", "Bob"].map((name, i) => ({ name, deck_id: decks[i]!.id })) } });
  await page.goto(`/#/game/${((await res.json()) as { game: { id: string } }).game.id}`);
  const pass = page.locator(".td-pass").first();
  await expect(pass).toBeVisible();
  const out = await page.evaluate(() => {
    const pass = getComputedStyle(document.querySelector(".td-pass")!);
    const root = getComputedStyle(document.documentElement);
    const plate = getComputedStyle(document.querySelector(".t3d-seat-main")!);
    const flag = document.querySelector(".t3d-flag");
    return { color: pass.color, transform: pass.textTransform, bg: pass.backgroundImage, plate: plate.backgroundImage,
      flag: flag ? getComputedStyle(flag).textTransform : "none", ink: root.getPropertyValue("--accent-ink").trim() };
  });
  // the root's --accent-ink as a computed colour
  const ink = await page.evaluate((c) => { const d = document.createElement("i"); d.style.color = c; document.body.appendChild(d); const v = getComputedStyle(d).color; d.remove(); return v; }, out.ink);
  await context.close();
  return { ...out, ink };
}

test("the pass button and the plaques wear the table theme, in sentence case", async ({ browser }) => {
  const dominaria = await look(browser, "dominaria");
  const ravnica = await look(browser, "ravnica");
  for (const t of [dominaria, ravnica]) {
    expect(t.color).toBe(t.ink);
    expect(t.transform).toBe("none");
    expect(t.flag).toBe("none");
  }
  expect(ravnica.plate).not.toBe(dominaria.plate);
  expect(ravnica.bg).not.toBe(dominaria.bg);
});
