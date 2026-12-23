import { expect, test } from "vitest";
import { poolSymbols } from "./manaPool";

test("pool symbols: counted colours in WUBRGC order, then remembered units", () => {
  expect(poolSymbols(undefined)).toEqual([]);
  expect(poolSymbols({ mana: {}, mana_units: [] })).toEqual([]);
  expect(poolSymbols({ mana: { G: 2, W: 1, R: 0 }, mana_units: [{ id: "u1", sym: "B", note: "", tags: [] }] } as never)).toEqual(["W", "G", "G", "B"]);
});
