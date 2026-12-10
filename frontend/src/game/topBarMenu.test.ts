import { beforeEach, describe, expect, it, vi } from "vitest";
import type { MenuItem } from "../components/ContextMenu";
import { useGame } from "../state/gameStore";
import type { GameView } from "../types/game";
import { tableMenu } from "./topBarMenu";

vi.mock("../table3d/renderer", () => ({ resolveRenderer: () => "3d" })); // (a browser with WebGL: the switch row is there)

/** A LAN table with the rules on, seen from `viewer`'s seat (p1 hosts). */
const view = (viewer: string, game: Record<string, unknown> = {}): GameView =>
  ({
    viewer,
    seat_order: ["p1", "p2"],
    players: [{ id: "p1", name: "Alice" }, { id: "p2", name: "Bob" }],
    turn: { active_player: "p1" },
    zones: {},
    cards: {},
    rules: { automation: "full", conceded: [], lost: {} },
    game: { mode: "lan", host_seat: "p1", seats: { p1: {}, p2: {} }, settings: {}, ...game },
  }) as unknown as GameView;

const rows = (items: MenuItem[]) => items.filter((i): i is Exclude<MenuItem, "separator"> => i !== "separator");

describe("the table's More menu", () => {
  beforeEach(() => useGame.setState({ view: view("p1"), actingAs: null }));

  it("has three sections, unique top-level labels and one Appearance row", () => {
    const top = rows(tableMenu(true));
    expect([...new Set(top.map((r) => r.section))]).toEqual(["Game", "Table", "Settings"]);
    expect(new Set(top.map((r) => r.label)).size).toBe(top.length);
    expect(top.filter((r) => /appearance/i.test(r.label))).toHaveLength(1);
  });

  it("holds every row the old flat list had", () => {
    const top = rows(tableMenu(true));
    const labels = top.map((r) => r.label);
    for (const l of ["Save game…", "Snapshots & history…", "Importer…", "Concede…", "Host tools…", "Solo tools", "Switch to the 2D table", "Views", "Layout",
      "Combat filter", "Select", "Clean up", "Day / night", "Tokens, counters and dice…", "Rules automation…", "Appearance…", "Settings…", "Sync", "Pod stats"]) {
      expect(labels).toContain(l);
    }
    const sub = (label: string) => top.find((r) => r.label === label)!.submenu!.map((r) => (r === "separator" ? r : r.label));
    expect(sub("Layout")).toEqual(["Free placement", "Tidy my lands", "Show token sources", "Hide counters & tools"]);
    expect(sub("Sync")).toEqual(["Resync my view", "Check sync with the host"]);
    expect(top.length).toBeLessThanOrEqual(19);
  });

  it("gives Importer and Concede their test ids, and opens the concede dialog", () => {
    const top = rows(tableMenu(true));
    expect(top.find((r) => r.label === "Importer…")?.testid).toBe("open-importer");
    const concede = top.find((r) => r.label === "Concede…")!;
    expect(concede.testid).toBe("concede");
    concede.onClick!();
    expect(useGame.getState().dialog).toBe("concede");
  });

  it("End game is in the menu only where the bar has none (a practice table)", () => {
    expect(rows(tableMenu(true)).some((r) => r.label === "End game…")).toBe(false);
    useGame.setState({ view: view("p1", { practice: true }) });
    expect(rows(tableMenu(true)).some((r) => r.label === "End game…")).toBe(true);
  });

  it("a guest gets no Host tools row; a player who cannot concede gets no Concede row; a spectator no Importer", () => {
    useGame.setState({ view: view("p2") });
    expect(rows(tableMenu(false)).some((r) => r.label === "Host tools…")).toBe(false);
    expect(rows(tableMenu(false))).toHaveLength(18);
    useGame.setState({ view: { ...view("p2"), rules: null } as unknown as GameView });
    expect(rows(tableMenu(false)).some((r) => r.label === "Concede…")).toBe(false);
    useGame.setState({ view: view("__spectator__") });
    expect(rows(tableMenu(false)).some((r) => r.testid === "open-importer")).toBe(false);
  });

  it("a spectator's More has no seat rows: Solo tools, Select, Clean up, Tidy my lands", () => {
    const seatRows = ["Solo tools", "Select", "Clean up"];
    const layout = (top: Exclude<MenuItem, "separator">[]) => top.find((r) => r.label === "Layout")!.submenu!.map((r) => (r === "separator" ? r : r.label));
    useGame.setState({ view: view("__spectator__") });
    const watching = rows(tableMenu(false));
    for (const l of seatRows) expect(watching.map((r) => r.label)).not.toContain(l);
    expect(layout(watching)).not.toContain("Tidy my lands");
    useGame.setState({ view: view("p2") });
    const seated = rows(tableMenu(false));
    for (const l of seatRows) expect(seated.map((r) => r.label)).toContain(l);
    expect(layout(seated)).toContain("Tidy my lands");
  });
});
