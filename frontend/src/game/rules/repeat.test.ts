import { describe, expect, it } from "vitest";
import { canRepeat, defaultStart, repeatAction } from "./RepeatPanel";
import { decidingFor } from "./RulesHud";

describe("Repeat panel", () => {
  it("guesses the loop: a block done twice, else the newest action with its answers", () => {
    expect(defaultStart(["Pass priority", "Activate Fountain", "Activate Well", "Choose: Pay {1}", "Activate Fountain", "Activate Well", "Choose: Pay {1}"])).toBe(4);
    expect(defaultStart(["Pass priority", "Activate Fountain", "Activate Well", "Choose: Pay {1}"])).toBe(2);
    expect(defaultStart(["Pass priority"])).toBe(0);
  });
  it("never starts a loop on an answer", () => {
    expect(defaultStart(["Activate Scepter", "Choose: Yes", "Choose: Yes"])).toBe(0);
  });
  it("offers Repeat for actions and answers, not for passes alone", () => {
    expect(canRepeat(["Pass priority", "Pass priority"])).toBe(false);
    expect(canRepeat([])).toBe(false);
    expect(canRepeat(["Choose: Twinflame", "Choose: Dualcaster Mage"])).toBe(true);
    expect(canRepeat(["Cast Reiterate", "Pass priority"])).toBe(true);
  });
  it("offers Repeat at a decision of the player I act for (controlling another player)", () => {
    expect(decidingFor({ decision: { player: "p1" } }, "p1")).toBe(true);
    expect(decidingFor({ decision: { player: "p2" }, acting_as: "p2" }, "p1")).toBe(true);
    expect(decidingFor({ decision: { player: "p2" } }, "p1")).toBe(false);
    expect(decidingFor({ decision: null, acting_as: "p2" }, "p1")).toBe(false);
  });
  it("sends the actions from the start to the newest, the times clamped, and the target", () => {
    expect(repeatAction(4, 1, 10, { kind: "none", value: 0 })).toEqual({ type: "repeat_sequence", count: 3, times: 10 });
    expect(repeatAction(4, 3, 9999, { kind: "none", value: 0 })).toEqual({ type: "repeat_sequence", count: 1, times: 500 });
    expect(repeatAction(4, 2, 500, { kind: "life_at_most", value: 0, player: "p2" }))
      .toEqual({ type: "repeat_sequence", count: 2, times: 500, until: { kind: "life_at_most", value: 0, player: "p2" } });
  });
});
