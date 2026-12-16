import { describe, expect, it } from "vitest";
import { pastedLink } from "./ImportDialog";

describe("pastedLink", () => {
  it("tells a pasted link where links go", () => {
    expect(pastedLink("  https://archidekt.com/decks/1/x \n", false)).toBe("Links need the Internet, which is off on this host. Paste the deck's text export instead.");
    expect(pastedLink("https://archidekt.com/decks/1/x", true)).toBe("That is a link. Use the Deck URL tab.");
  });
  it("leaves a deck list alone", () => {
    expect(pastedLink("1 Sol Ring\n1 Opt", false)).toBeNull();
    expect(pastedLink("1 Sol Ring\nhttps://x.y", true)).toBeNull();
    expect(pastedLink("", true)).toBeNull();
  });
});
