import { afterEach, describe, expect, it, vi } from "vitest";
import { forgetSeat, rememberSeat, seatToken } from "./games";

afterEach(() => vi.unstubAllGlobals());

describe("forgetSeat", () => {
  it("drops the remembered token", () => {
    const m = new Map<string, string>();
    vi.stubGlobal("localStorage", { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => m.set(k, v), removeItem: (k: string) => m.delete(k) });
    rememberSeat("g1", "tok");
    expect(seatToken("g1")).toBe("tok");
    forgetSeat("g1");
    expect(seatToken("g1")).toBeNull();
  });
  it("survives unavailable storage", () => {
    vi.stubGlobal("localStorage", { removeItem: () => { throw new Error("blocked"); } });
    expect(() => forgetSeat("g1")).not.toThrow();
  });
});
