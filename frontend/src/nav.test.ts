import { describe, expect, it } from "vitest";
import { NAV, pageTitle } from "./nav";

describe("the one destination list", () => {
  it("has unique keys and addresses", () => {
    expect(new Set(NAV.map((n) => n.key)).size).toBe(NAV.length);
    expect(new Set(NAV.map((n) => n.href)).size).toBe(NAV.length);
    for (const n of NAV) expect(n.href).toBe(`#/${n.key}`);
  });
  it("lists the main group, then the tools", () => {
    expect(NAV.map((n) => n.label)).toEqual(["Play", "Decks", "Cards", "Pod stats", "Teach Fyodor", "Assets", "Settings"]);
    expect(NAV.map((n) => n.group)).toEqual(["main", "main", "main", "main", "tools", "tools", "tools"]);
    expect(NAV.find((n) => n.key === "assets")?.title).toBe("Sleeves, playmats and table images");
  });
  it("names the tab after the page", () => {
    expect(pageTitle("")).toBe("Fyodor");
    expect(pageTitle("teach")).toBe("Teach Fyodor · Fyodor");
    expect(pageTitle("stats")).toBe("Pod stats · Fyodor");
    expect(pageTitle("nonsense")).toBe("Fyodor");
  });
});
