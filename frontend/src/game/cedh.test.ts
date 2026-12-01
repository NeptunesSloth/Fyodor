import { describe, expect, it } from "vitest";
import { NO_TAKE_BACKS, bagNote, clockHint, deletedHint, graveyardConfirm } from "./cedh";

// -- cEDH match -- copy that promises Undo or calls the clock optional is false at a cEDH table.
describe("cEDH copy", () => {
  it("the graveyard confirm promises Undo only at a casual table", () => {
    expect(graveyardConfirm(3, false)).toBe("Put 3 cards into the graveyard? Undo (Ctrl+Z) brings them back.");
    expect(graveyardConfirm(1, false)).toBe("Put a commander into the graveyard? Undo (Ctrl+Z) brings it back.");
    expect(graveyardConfirm(3, true)).toBe(`Put 3 cards into the graveyard? ${NO_TAKE_BACKS}`);
    expect(graveyardConfirm(1, true)).toBe(`Put a commander into the graveyard? ${NO_TAKE_BACKS}`);
    expect(graveyardConfirm(1, true)).not.toMatch(/Undo|Ctrl\+Z/);
  });
  it("the clock footer calls the clock optional only at a casual table", () => {
    expect(clockHint(false)).toMatch(/^An optional clock for the whole game/);
    expect(clockHint(true)).not.toMatch(/optional/i);
    expect(clockHint(true)).toMatch(/^The turn clock is part of this cEDH match/);
    expect(clockHint(true)).toContain("It never concedes for anyone.");
  });
  it("the Table-section hint and the extras bag promise no undo at a cEDH table", () => {
    expect(deletedHint(false)).toContain("Undo (Ctrl+Z) restores anything deleted by mistake.");
    expect(bagNote(false)).toContain("Ctrl+Z takes it back");
    for (const text of [deletedHint(true), bagNote(true)]) {
      expect(text).not.toMatch(/Undo|Ctrl\+Z/);
      expect(text).toContain(NO_TAKE_BACKS);
    }
  });
});
