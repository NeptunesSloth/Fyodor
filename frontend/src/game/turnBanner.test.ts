import { describe, expect, it } from "vitest";
import type { GameView } from "../types/game";
import { announces, turnBanner } from "./TurnBanner";

const view = (over: Record<string, unknown> = {}) => ({
  viewer: "p1", seat_order: ["p1", "p2"], game: { id: "g", mode: "lan", night: null },
  players: [{ id: "p1", name: "Alice", color: "#d4a852" }, { id: "p2", name: "Bob", color: "#5fa8d3" }],
  turn: { number: 3, active_player: "p1", phase: "untap" }, rules: { conceded: [], lost: {} }, ...over,
}) as unknown as GameView;

describe("the your-turn banner", () => {
  it("announces my own turn at a LAN table, in my seat colour, once per turn", () => {
    expect(turnBanner(view(), "p1")).toEqual({ key: "g:3:p1", text: "Your turn", color: "#d4a852" });
    expect(turnBanner(view({ turn: { number: 4, active_player: "p1", phase: "untap" } }), "p1")?.key).toBe("g:4:p1"); // (an extra turn too)
  });
  it("says nothing on someone else's turn, to a spectator, during opening hands or once I am out", () => {
    expect(turnBanner(view(), "p2")).toBeNull();
    expect(turnBanner(view({ viewer: "__spectator__" }), "p1")).toBeNull();
    expect(turnBanner(view({ pregame: { finished: false } }), "p1")).toBeNull();
    expect(turnBanner(view({ rules: { conceded: ["p1"], lost: {} } }), "p1")).toBeNull();
  });
  it("leaves a hot-seat table to its own hand-over cover", () => {
    expect(turnBanner(view({ game: { id: "g", mode: "local", night: null } }), "p1")).toBeNull();
  });
});

describe("which turns are announced", () => {
  it("not the game as I opened it, then each new turn of mine once", () => {
    let s = announces(undefined, "g", "g:3:p1"); // opened mid-turn
    expect(s.announce).toBe(false);
    s = announces(s.seen, "g", null); // someone else's turn
    expect(s.announce).toBe(false);
    s = announces(s.seen, "g", "g:5:p1");
    expect(s.announce).toBe(true);
  });
  it("opened on someone else's turn, my first turn is announced", () => {
    const s = announces(undefined, "g", null);
    expect(announces(s.seen, "g", "g:2:p1").announce).toBe(true);
  });
  it("Undo back into a turn I was told about, and another game on the same screen, say nothing", () => {
    let s = announces(announces(undefined, "g", null).seen, "g", "g:5:p1");
    s = announces(s.seen, "g", null);
    expect(announces(s.seen, "g", "g:5:p1").announce).toBe(false); // undone back into turn 5
    expect(announces(s.seen, "g", "g:3:p1").announce).toBe(false); // or an earlier one
    const other = announces(s.seen, "h", "h:9:p1"); // a different game, my turn under way
    expect(other.announce).toBe(false);
    expect(announces(other.seen, "h", "h:11:p1").announce).toBe(true);
  });
});
