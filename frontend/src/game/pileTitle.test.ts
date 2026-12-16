import { describe, expect, it } from "vitest";
import { pileTitle } from "./pileTitle";

describe("a pile's title", () => {
  it("names whose pile it is and how many cards it holds", () => {
    expect(pileTitle("p1", "p1", "Alice", "library", 99)).toBe("Your library (99)");
    expect(pileTitle("p2", "p1", "Bob", "graveyard", 7)).toBe("Bob's graveyard (7)");
    expect(pileTitle("p2", "p1", "Bob", "command", 1)).toBe("Bob's command zone");
  });
});
