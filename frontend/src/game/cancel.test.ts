import { describe, expect, it } from "vitest";
import { cancelStep } from "./cancel";

const none = { selection: false, browser: false, look: false, focus: false, logOpen: false };

describe("cancelStep: what one Escape undoes at the table", () => {
  it("clears a selection, a zone browser or a look view first", () => {
    expect(cancelStep({ ...none, selection: true, focus: true, logOpen: true })).toBe("clear");
    expect(cancelStep({ ...none, browser: true, focus: true })).toBe("clear");
    expect(cancelStep({ ...none, look: true, logOpen: true })).toBe("clear");
  });
  it("then leaves a Look at a board", () => {
    expect(cancelStep({ ...none, focus: true, logOpen: true })).toBe("leave-look");
  });
  it("then closes the log", () => {
    expect(cancelStep({ ...none, logOpen: true })).toBe("close-log");
  });
  it("else does nothing", () => {
    expect(cancelStep(none)).toBe("none");
  });
});
