import { expect, test } from "vitest";
import { grouped, poolSymbols } from "./manaPool";

test("pool symbols: counted colours in WUBRGC order, then remembered units", () => {
  expect(poolSymbols(undefined)).toEqual([]);
  expect(poolSymbols({ mana: {}, mana_units: [] })).toEqual([]);
  expect(poolSymbols({ mana: { G: 2, W: 1, R: 0 }, mana_units: [{ id: "u1", sym: "B", note: "", tags: [] }] } as never)).toEqual(["W", "G", "G", "B"]);
});

test("grouped: a count per symbol, in first-seen order", () => {
  expect(grouped([])).toEqual([]);
  expect(grouped(["R", "R", "G", "any", "R", "U/G"])).toEqual([["R", 3], ["G", 1], ["any", 1], ["U/G", 1]]);
});

test("pool symbols: snow (and any other key the server keeps) counts, after the six", () => {
  expect(poolSymbols({ mana: { S: 2, R: 1 }, mana_units: [] } as never)).toEqual(["R", "S", "S"]);
});
