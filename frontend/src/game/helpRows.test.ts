import { describe, expect, it } from "vitest";
import { helpRows } from "./Dialogs";

describe("Help's rows", () => {
  it("the 2D table drops the 3D table's camera rows and marks", () => {
    const two = helpRows(false, true);
    expect(two.keys.some(([, v]) => v.startsWith("3D table:"))).toBe(false);
    expect(two.legend).toEqual([]);
    const three = helpRows(true, true);
    expect(three.keys.filter(([, v]) => v.startsWith("3D table:")).length).toBeGreaterThanOrEqual(6);
    expect(three.legend.length).toBeGreaterThan(0);
    expect(three.keys.length).toBe(two.keys.length + three.keys.filter(([, v]) => v.startsWith("3D table:")).length);
  });
});
