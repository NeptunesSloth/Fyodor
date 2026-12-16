import { describe, expect, it } from "vitest";
import type { LobbySeat } from "../types/game";
import { hostCanStart } from "./lobbyStart";

const deck = { name: "Superfriends" } as LobbySeat["deck"];
const seat = (over: Partial<LobbySeat> = {}): LobbySeat =>
  ({ id: "p1", name: "Alice", color: "#c00", claimed: true, connected: true, ready: false, host: true, deck, ...over });

describe("Start game for a host who has not pressed Ready", () => {
  it("starts when nothing blocks", () => expect(hostCanStart([], seat({ ready: true }))).toBe(true));
  it("starts when the one blocker is the host's own Ready", () => expect(hostCanStart(["Alice isn't ready"], seat())).toBe(true));
  it("waits when the host is ready and something else blocks", () => expect(hostCanStart(["Bob isn't ready"], seat({ ready: true }))).toBe(false));
  it("waits when the host has no deck", () => expect(hostCanStart(["Alice hasn't chosen a deck"], seat({ deck: null }))).toBe(false));
  it("waits with two blockers", () => expect(hostCanStart(["Alice isn't ready", "Bob isn't ready"], seat())).toBe(false));
  it("is never a guest's", () => {
    expect(hostCanStart(["Bob isn't ready"], seat({ host: false }))).toBe(false);
    expect(hostCanStart(["Bob isn't ready"], null)).toBe(false);
  });
});
