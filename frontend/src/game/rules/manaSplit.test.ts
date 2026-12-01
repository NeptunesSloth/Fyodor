import { describe, expect, it } from "vitest";
import { manaSplit, splitOption } from "./RulesHud";

describe("Vivi Ornitier's mana as a number (vivi loops finding 6)", () => {
  const display = { kind: "mana_split", colors: ["U", "R"], total: 3, ids: ["3", "2", "1", "0"] };
  it("reads the split the server sends, and nothing else", () => {
    expect(manaSplit(display)).toEqual({ colors: ["U", "R"], total: 3, ids: ["3", "2", "1", "0"] });
    expect(manaSplit({ kind: "payment" })).toBeNull();
    expect(manaSplit(undefined)).toBeNull();
    expect(manaSplit({ ...display, ids: ["0"] })).toBeNull();
  });
  it("answers with the option for that many of the first color, clamped", () => {
    const split = manaSplit(display)!;
    expect(splitOption(split, 2)).toBe("1");
    expect(splitOption(split, 0)).toBe("3");
    expect(splitOption(split, 9)).toBe("0");
    expect(splitOption(split, -1)).toBe("3");
  });
});
