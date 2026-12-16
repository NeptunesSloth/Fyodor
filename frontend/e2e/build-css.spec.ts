import { expect, test } from "@playwright/test";

// A :-webkit-any() twin of an :is() rule has a higher specificity than the rule as written: it cancelled the pages' own
// margins and focus rings in the production build only (vite.config.ts, build.cssTarget).
test("the built stylesheet keeps :is() as written", async ({ page, request }) => {
  await page.goto("/");
  const sheets = await page.locator('link[rel="stylesheet"]').evaluateAll((links) => links.map((l) => (l as HTMLLinkElement).href));
  expect(sheets.length).toBeGreaterThan(0);
  for (const href of sheets) expect(await (await request.get(href)).text()).not.toContain(":-webkit-any(");
});
