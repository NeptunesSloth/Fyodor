import { describe, expect, it } from "vitest";
import { nextRow, type MenuItem } from "./ContextMenu";

const rows: MenuItem[] = [{ label: "A", disabled: true }, { label: "B" }, "separator", { label: "C", disabled: true }, { label: "D" }];

describe("nextRow: the arrow keys in a menu", () => {
  it("starts at the first or last enabled row", () => {
    expect(nextRow(rows, -1, "ArrowDown")).toBe(1);
    expect(nextRow(rows, -1, "ArrowUp")).toBe(4);
  });
  it("skips separators and disabled rows", () => {
    expect(nextRow(rows, 1, "ArrowDown")).toBe(4);
    expect(nextRow(rows, 4, "ArrowUp")).toBe(1);
  });
  it("wraps at both ends", () => {
    expect(nextRow(rows, 4, "ArrowDown")).toBe(1);
    expect(nextRow(rows, 1, "ArrowUp")).toBe(4);
  });
  it("is -1 when no row can be chosen", () => {
    expect(nextRow([{ label: "X", disabled: true }, "separator"], -1, "ArrowDown")).toBe(-1);
    expect(nextRow([], -1, "ArrowDown")).toBe(-1);
  });
});
