import { describe, expect, it } from "vitest";
import { bagAnchor, clearOf } from "./bagAnchor";

const screen = { width: 1440, height: 900 };

describe("where a drawer's bag chits stack", () => {
  it("under an opponent's plaque at the top of the table", () => {
    expect(bagAnchor({ left: 12, top: 80, right: 170, bottom: 130 }, screen)).toEqual({ left: 12, top: 138 });
  });
  it("beside your own plaque in the rail", () => {
    expect(bagAnchor({ left: 10, top: 460, right: 180, bottom: 560 }, screen)).toEqual({ left: 190, top: 460 });
  });
  it("over your hand chip on the 3D table, where your heart, Mulligan and the Bag of Extras are beside it", () => {
    // (a 1v1 table at 1440x900: the chip, then the heart at 602, Mulligan at 720 and the Bag at 751, all on its row)
    expect(bagAnchor({ left: 534, top: 704, right: 574, bottom: 732 }, screen, 48)).toEqual({ left: 534, top: 648, up: true });
    expect(bagAnchor({ left: 534, top: 704, right: 574, bottom: 732 }, screen, 96)).toEqual({ left: 534, top: 600, up: true });
    // a far seat's chip, up the screen: under it, as on the 2D table
    expect(bagAnchor({ left: 540, top: 140, right: 580, bottom: 168 }, screen, 48)).toEqual({ left: 540, top: 176 });
  });
  it("always on screen", () => {
    const at = bagAnchor({ left: 1400, top: 20, right: 1500, bottom: 30 }, screen);
    expect(at.left).toBeLessThanOrEqual(1440 - 260 - 8);
    expect(at.top).toBeGreaterThanOrEqual(52);
  });
});

describe("a drawer's chits keep clear of what is already showing", () => {
  it("move down past a dice result line they would cover", () => {
    expect(clearOf({ left: 12, top: 150 }, 230, 90, [{ left: 215, top: 189, right: 415, bottom: 216 }])).toEqual({ left: 12, top: 222 });
  });
  it("stay put when nothing is in the way, and pass several obstacles in turn", () => {
    expect(clearOf({ left: 12, top: 150 }, 230, 40, [{ left: 600, top: 150, right: 700, bottom: 200 }])).toEqual({ left: 12, top: 150 });
    const taken = [{ left: 0, top: 160, right: 100, bottom: 180 }, { left: 0, top: 200, right: 100, bottom: 230 }];
    expect(clearOf({ left: 12, top: 150 }, 230, 40, taken)).toEqual({ left: 12, top: 236 });
  });
  it("move up past a dice result line when they sit over their plaque (never down onto the heart and seat buttons)", () => {
    expect(clearOf({ left: 534, top: 648, up: true }, 260, 48, [{ left: 600, top: 660, right: 800, bottom: 687 }])).toEqual({ left: 534, top: 606 });
  });
});
