import { describe, expect, it } from "vitest";
import { anchorSpot } from "./anchors";

describe("the selection toolbar's spot over its card", () => {
  const W = 300, H = 40, VW = 1366, VH = 768;
  const card = (cx: number) => ({ left: cx - 30, top: 400, right: cx + 30, bottom: 480 });
  it("nothing in the way: above, centred", () => {
    expect(anchorSpot(card(600), W, H, [], VW, VH)).toEqual({ x: 450, y: 350, below: false });
  });
  it("a box on the centred spot: slid clear of it on the card's side", () => {
    const box = { left: 640, top: 340, right: 700, bottom: 380 };
    const left = anchorSpot(card(600), W, H, [box], VW, VH);
    expect(left).toMatchObject({ y: 350, below: false });
    expect(left.x + W).toBeLessThanOrEqual(box.left);
    const right = anchorSpot(card(740), W, H, [{ left: 640, top: 340, right: 700, bottom: 380 }], VW, VH);
    expect(right).toMatchObject({ y: 350, below: false });
    expect(right.x).toBeGreaterThanOrEqual(700);
  });
  it("a box right over the card: below it", () => {
    expect(anchorSpot(card(600), W, H, [{ left: 560, top: 340, right: 640, bottom: 380 }], VW, VH)).toMatchObject({ y: 490, below: true });
  });
  it("nothing fits: above, as before", () => {
    expect(anchorSpot(card(600), W, H, [{ left: 0, top: 0, right: VW, bottom: VH }], VW, VH)).toMatchObject({ y: 350, below: false });
  });
});
