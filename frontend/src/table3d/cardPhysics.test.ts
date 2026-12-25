import { describe, expect, it } from "vitest";
import { slide, type SlideCard, throwLanding, tossPose, THROW_SPEED } from "./cardPhysics";
import { MAT_D, MAT_W, seats, toWorld } from "./layout";

const card = (id: string, x: number, z: number, extra: Partial<SlideCard> = {}): SlideCard => ({ id, x, z, w: 0.84, d: 1.17, ...extra });
const HW = 5.7;
const HD = 4;

describe("card physics (cannon-es flicks)", () => {
  it("slides a flicked card on, slowing to a stop on the felt", () => {
    const { rest } = slide([card("a", -3, 0, { vx: 8 })], HW, HD);
    const [x, z] = rest.get("a")!;
    expect(x).toBeGreaterThan(-1); // went a good way
    expect(x).toBeLessThan(HW); // and stopped on the mat
    expect(z).toBeCloseTo(0, 5); // straight, square to the mat
  });

  it("knocks a card in its way aside, and leaves the rest alone", () => {
    const { rest } = slide([card("a", -3, 0, { vx: 9 }), card("b", 0, 0), card("far", 0, 3)], HW, HD);
    expect(rest.get("b")![0]).toBeGreaterThan(0.3); // pushed along
    expect(rest.has("far")).toBe(false); // untouched
  });

  it("keeps piles: cards under the flicked one, and cards overlapping each other, don't burst apart", () => {
    const pile = [card("p1", 2, 2), card("p2", 2.16, 2), card("p3", 2.32, 2)];
    const { rest } = slide([card("a", -2, 0, { vx: 6 }), card("under", -2, 0.1), ...pile], HW, HD);
    expect(rest.has("under")).toBe(false);
    for (const p of pile) expect(rest.has(p.id)).toBe(false);
  });

  it("stops at the edge of the mat", () => {
    const { rest } = slide([card("a", 3, 0, { vx: 40 })], HW, HD);
    expect(rest.get("a")![0]).toBeLessThanOrEqual(HW - 0.42 + 1e-3);
  });
});

describe("a thrown card in the air (drawing only)", () => {
  it("leaves the felt in an arc and is flat on it again well before the slide ends", () => {
    expect(tossPose(10, 4.5, 0, 200)).toEqual({ lift: 0, tilt: -0, spin: 0 });
    const mid = tossPose(10, 4.5, 55, 200);
    expect(mid.lift).toBeGreaterThan(0.5);
    expect(mid.tilt).toBeLessThan(0);
    expect(tossPose(10, 4.5, 120, 200)).toEqual({ lift: 0, tilt: 0, spin: 0 });
    expect(tossPose(10, 4.5, 200, 200)).toEqual({ lift: 0, tilt: 0, spin: 0 }); // (reduced motion plays the last frame)
  });
  it("a harder throw goes higher, and only a hard one turns over flat", () => {
    expect(tossPose(16, 4.5, 55, 200).lift).toBeGreaterThan(tossPose(6, 4.5, 55, 200).lift);
    expect(tossPose(6, 4.5, 55, 200).spin).toBe(0);
    expect(tossPose(16, 4.5, 55, 200).spin).toBeCloseTo(Math.PI);
  });
});

describe("a hard throw at another mat", () => {
  const table = seats(["p1", "p2", "p3", "p4"], "p1");
  const mine = table.find((s) => s.player === "p1")!;
  const others = table.filter((s) => s !== mine);
  const across = others.filter((s) => s.rot !== mine.rot);
  const beside = others.filter((s) => s.rot === mine.rot);
  const from = toWorld(mine, 0, 0);
  const toward = (seat: (typeof table)[number], speed: number): [number, number] => {
    const d = Math.hypot(seat.x - from[0], seat.z - from[1]);
    return [((seat.x - from[0]) / d) * speed, ((seat.z - from[1]) / d) * speed];
  };
  it("lands on the mat across the table it was aimed at, inside its edges", () => {
    expect(across.length).toBe(2);
    for (const seat of across) {
      const land = throwLanding(from, toward(seat, THROW_SPEED + 10), mine, others);
      expect(land?.seat.player).toBe(seat.player);
      expect(Math.abs(land!.at[0])).toBeLessThanOrEqual(MAT_W / 2);
      expect(Math.abs(land!.at[1])).toBeLessThanOrEqual(MAT_D / 2);
    }
  });
  it("a brisk drag, a throw aimed at no mat and one back at my own seat all stay home", () => {
    const seat = across[0]!;
    expect(throwLanding(from, toward(seat, 20), mine, others)).toBeNull();
    expect(throwLanding(from, toward(seat, THROW_SPEED + 10), mine, [{ ...seat, x: seat.x * 50 + 500, z: seat.z * 50 + 500 }])).toBeNull();
    const [bx, bz] = toWorld(mine, 0, 1); // straight back toward my own seat: off the table
    expect(throwLanding(from, [(bx - from[0]) * 80, (bz - from[1]) * 80], mine, others)).toBeNull();
  });
  it("along my own row is a reorder, never a throw: however hard, from anywhere in the row", () => {
    expect(beside.length).toBe(1);
    for (const lx of [-MAT_W / 2 + 1, 0, MAT_W / 2 - 1]) {
      for (const dir of [-1, 1]) {
        for (const speed of [12, THROW_SPEED, 200]) {
          const at = toWorld(mine, lx, 0);
          const [ax, az] = toWorld(mine, lx + dir, 0);
          expect(throwLanding(at, [(ax - at[0]) * speed, (az - at[1]) * speed], mine, others)).toBeNull();
        }
      }
    }
  });
});
