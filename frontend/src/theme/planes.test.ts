import { describe, expect, it } from "vitest";
import { accentLow, contrast, cssTokens, PLANES, textFaint } from "./planes";

describe("plane tokens", () => {
  it("measures contrast like WCAG", () => {
    expect(contrast("#000000", "#ffffff")).toBeCloseTo(21, 0);
    expect(contrast("#777777", "#777777")).toBeCloseTo(1, 5);
  });

  it("keeps dark ink readable on every stop of every plane's brass buttons", () => {
    for (const p of PLANES) {
      for (const stop of [p.ui.accent2, p.ui.accent, accentLow(p)]) {
        expect(contrast(stop, p.ui.accentInk), `${p.id} ${stop}`).toBeGreaterThanOrEqual(4.5);
      }
    }
  });

  it("keeps primary text readable on every plane's background", () => {
    for (const p of PLANES) {
      expect(contrast(p.ui.text, p.ui.bg), p.id).toBeGreaterThanOrEqual(7);
      expect(contrast(p.ui.textDim, p.ui.bg), p.id).toBeGreaterThanOrEqual(4.5);
      expect(contrast(textFaint(p), p.ui.bg), p.id).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("keeps text, dim and faint text readable on both stops of the steel every dialog and panel uses", () => {
    for (const p of PLANES) {
      const t = cssTokens(p);
      for (const stop of [t["--steel-hi"]!, t["--steel-lo"]!]) {
        for (const ink of [p.ui.text, p.ui.textDim, textFaint(p)]) expect(contrast(ink, stop), `${p.id} ${ink} on ${stop}`).toBeGreaterThanOrEqual(4.5);
      }
    }
  });

  it("keeps the priority colour cool on every plane: far from the danger red and the attack beam, and readable on its HUD", () => {
    const hue = (c: string) => {
      const [r, g, b] = [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16) / 255) as [number, number, number];
      const max = Math.max(r, g, b), d = max - Math.min(r, g, b);
      const h = d === 0 ? 0 : max === r ? ((g - b) / d) % 6 : max === g ? (b - r) / d + 2 : (r - g) / d + 4;
      return (h * 60 + 360) % 360;
    };
    const apart = (a: number, b: number) => Math.min(Math.abs(a - b), 360 - Math.abs(a - b));
    for (const p of PLANES) {
      for (const warn of ["#e0645c", "#ff5a2a"]) expect(apart(hue(p.ui.select), hue(warn)), `${p.id} ${p.ui.select}`).toBeGreaterThanOrEqual(40);
      const t = cssTokens(p);
      for (const stop of [t["--steel-hi"]!, t["--steel-lo"]!]) expect(contrast(p.ui.select, stop), `${p.id} on ${stop}`).toBeGreaterThanOrEqual(4.5);
    }
  });
});
