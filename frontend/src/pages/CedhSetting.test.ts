import { createElement } from "react";
import { describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { CedhSetting } from "./CedhSetting";

const html = (value: boolean) => renderToStaticMarkup(createElement(CedhSetting, { value, onChange: vi.fn() }));
const HINT =
  "d20 picks the first player, Commander London mulligan, no take-backs (no undo, redo, restore or hand save), turn clock on. Locked once the game starts; you can switch it off between games.";

describe("CedhSetting", () => {
  it("is a cEDH match checkbox, checked or not", () => {
    const box = (v: boolean) => html(v).match(/<input[^>]*data-testid="lobby-cedh"[^>]*>/)?.[0] ?? "";
    expect(box(true)).toContain('type="checkbox"');
    expect(box(true)).toContain('checked=""');
    expect(box(false)).toContain('type="checkbox"');
    expect(box(false)).not.toContain("checked");
    expect(html(false)).toContain("cEDH match");
  });
  it("says what a cEDH match means", () => {
    expect(html(false)).toContain(HINT);
    expect(html(true)).toContain(HINT);
  });
});
