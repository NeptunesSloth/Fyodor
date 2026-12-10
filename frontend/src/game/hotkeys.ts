/**
 * The single table of keyboard shortcuts. Every binding is declared here once, so the help
 * screen lists them and a unit test guarantees that no two actions share a key.
 * A key string is `[ctrl+][shift+]key` with `key` = KeyboardEvent.key lower-cased
 * ("ctrl" also matches ⌘ on macOS).
 */
export type HotkeyId =
  | "undo"
  | "redo"
  | "tap"
  | "draw"
  | "next_step"
  | "next_turn"
  | "untap_all"
  | "turn_over"
  | "to_graveyard"
  | "cancel"
  | "help"
  | "respond"
  | "pass"
  | "resolve_all"
  | "auto_pass"
  | "hud"
  | "cam_seat"
  | "cam_player"
  | "cam_table"
  | "cam_focus"
  | "cam_stack"
  | "cam_combat"
  | "cam_reset"
  | "cam_names"
  | "cam_pan"
  | "ping"
  | "hand_sort"
  | "hand_browse"
  | "dice"
  | "token_math"
  | "combat_filter"
  | "attack_all";

/** Settings → Keys lists the shortcuts under these headings, in this order. */
export const HOTKEY_GROUPS = ["Turn", "Cards", "Table", "View"] as const;
export type HotkeyGroup = (typeof HOTKEY_GROUPS)[number];

export interface Hotkey {
  id: HotkeyId;
  keys: string[];
  label: string;
  group: HotkeyGroup;
}

/** Shift+P at a table with rules automation: what the dial's End turn does (manual tables: the response checks' auto-pass, above). */
export const AUTO_PASS_RULES = "End turn: pass to the next turn (in your turn you attack with nothing); another player's spell or ability, or a choice you must make, still stops you";

/** A shortcut's description for this table: Shift+P does something else once the rules engine runs priority. */
export const hotkeyLabel = (h: Hotkey, automated: boolean): string => (h.id === "auto_pass" && automated ? AUTO_PASS_RULES : h.label);

export const HOTKEYS: Hotkey[] = [
  { id: "undo", keys: ["ctrl+z"], label: "Undo", group: "Turn" },
  { id: "redo", keys: ["ctrl+shift+z", "ctrl+y"], label: "Redo", group: "Turn" },
  { id: "tap", keys: ["t", " "], label: "Tap / untap selected or hovered", group: "Cards" },
  { id: "draw", keys: ["d"], label: "Draw a card", group: "Cards" },
  { id: "next_step", keys: ["n"], label: "Next step", group: "Turn" },
  { id: "next_turn", keys: ["shift+n"], label: "Next turn", group: "Turn" },
  { id: "untap_all", keys: ["u"], label: "Untap all your permanents", group: "Cards" },
  { id: "turn_over", keys: ["f"], label: "Turn over (double-faced card)", group: "Cards" },
  { id: "to_graveyard", keys: ["delete", "backspace"], label: "Put selected into their owner's graveyard", group: "Cards" },
  { id: "cancel", keys: ["escape"], label: "Clear selection / close views", group: "Table" },
  { id: "help", keys: ["shift+?", "?"], label: "Show shortcuts", group: "Table" },
  { id: "respond", keys: ["r"], label: "I have a response! Hold the game for your answer while someone else has priority (again: cancel); in a response check: Respond", group: "Turn" },
  { id: "pass", keys: ["p"], label: "Pass priority (manual play: the dial's main button)", group: "Turn" },
  { id: "resolve_all", keys: ["shift+ "], label: "Resolve all: keep passing until the stack is empty (stops for a decision or a card you could cast)", group: "Turn" },
  { id: "auto_pass", keys: ["shift+p"], label: "Auto-pass the response checks for the rest of this turn", group: "Turn" },
  { id: "hud", keys: ["h"], label: "Hide / show player counters & tools", group: "Table" },
  { id: "cam_seat", keys: ["1"], label: "Look from your seat (2D: the whole table)", group: "View" },
  { id: "cam_player", keys: ["2", "3", "4", "5", "6"], label: "Look at the next players' boards, in seat order", group: "View" },
  { id: "cam_table", keys: ["0"], label: "Look over the whole table", group: "View" },
  { id: "cam_focus", keys: ["c"], label: "Focus the hovered card: 3D zooms to it, 2D looks at its board (C or Esc to return)", group: "View" },
  { id: "cam_stack", keys: ["k"], label: "Focus the stack (K or Esc to return)", group: "View" },
  { id: "cam_combat", keys: ["x"], label: "Focus the current combat (X or Esc to return)", group: "View" },
  { id: "cam_reset", keys: ["home"], label: "3D table: back to your seat", group: "View" },
  { id: "cam_names", keys: ["v"], label: "3D table: show / hide the names of all cards on the table", group: "View" },
  {
    id: "cam_pan", keys: ["arrowleft", "arrowright", "arrowup", "arrowdown", "shift+arrowleft", "shift+arrowright", "shift+arrowup", "shift+arrowdown"],
    label: "3D table: move the view across the table (Shift: faster; while choosing targets the arrows pick them)", group: "View",
  },
  { id: "ping", keys: ["g"], label: "Ping what the pointer is on, for everyone (or Alt+click)", group: "Table" },
  { id: "hand_sort", keys: ["s"], label: "Sort your hand: as drawn → mana value → colour → type → name", group: "Cards" },
  { id: "hand_browse", keys: ["shift+h"], label: "Your whole hand as a grid: filter, sort, drag or double-click to play (open / close)", group: "Cards" },
  { id: "dice", keys: ["shift+r"], label: "Roll dice: open / close the roll panel (Enter rolls)", group: "Table" },
  { id: "token_math", keys: ["shift+t"], label: "Token math: Scute Swarm, landfall, copies and token doublers worked out (open / close)", group: "Table" },
  { id: "combat_filter", keys: ["b"], label: "Combat filter: all permanents → creatures only → can attack / block (dims the rest)", group: "Table" },
  { id: "attack_all", keys: ["a"], label: "Declaring attackers: attack with everything that can (again: at the next defender, then none)", group: "Turn" },
];

export function comboOf(e: Pick<KeyboardEvent, "key" | "ctrlKey" | "metaKey" | "shiftKey">): string {
  const key = e.key.toLowerCase();
  const parts = [];
  if (e.ctrlKey || e.metaKey) parts.push("ctrl");
  if (e.shiftKey && key !== "shift") parts.push("shift");
  parts.push(key);
  return parts.join("+");
}

/** The effective table: defaults with the profile's remapped keys applied. */
export function effectiveHotkeys(keymap: Record<string, string[]> = {}): Hotkey[] {
  return HOTKEYS.map((h) => (keymap[h.id]?.length ? { ...h, keys: keymap[h.id]! } : h));
}

let cacheKey = "";
let byCombo = new Map<string, HotkeyId>();

export function matchHotkey(e: Pick<KeyboardEvent, "key" | "ctrlKey" | "metaKey" | "shiftKey">, keymap: Record<string, string[]> = {}): HotkeyId | null {
  const key = JSON.stringify(keymap);
  if (key !== cacheKey) {
    cacheKey = key;
    // a key the player chose wins over a default that came later (a new shortcut never takes a remapped key away)
    const list = effectiveHotkeys(keymap);
    const mine = (h: Hotkey) => !!keymap[h.id]?.length;
    byCombo = new Map([...list.filter((h) => !mine(h)), ...list.filter(mine)].flatMap((h) => h.keys.map((k) => [k, h.id] as [string, HotkeyId])));
  }
  return byCombo.get(comboOf(e)) ?? null;
}

/** Bookmarks are fixed: Ctrl+1…9 recalls a view, Ctrl+Shift+1…9 saves it (matched by physical key). */
export function bookmarkSlot(e: Pick<KeyboardEvent, "code" | "ctrlKey" | "metaKey" | "shiftKey">): { slot: number; save: boolean } | null {
  const m = /^Digit([1-9])$/.exec(e.code);
  if (!m || !(e.ctrlKey || e.metaKey)) return null;
  return { slot: Number(m[1]), save: e.shiftKey };
}

/** Every key bound to more than one action, in the words the list uses ("N: Draw a card / Next step"; must be empty). */
export function collisions(list: Hotkey[] = HOTKEYS): string[] {
  const seen = new Map<string, string>();
  const out: string[] = [];
  for (const h of list) for (const k of h.keys) {
    const name = h.label || h.id;
    if (seen.has(k)) out.push(`${keyCap(k)}: ${seen.get(k)} / ${name}`);
    seen.set(k, name);
  }
  return out;
}

/** How a shortcut reads on a button: "T", "Shift+N", "Space" (the first key, after remapping). */
export function keyLabel(id: HotkeyId, keymap: Record<string, string[]> = {}): string | null {
  const key = effectiveHotkeys(keymap).find((h) => h.id === id)?.keys[0];
  if (!key) return null;
  return key.split("+").map((p) => (p === " " ? "Space" : p === "ctrl" ? "Ctrl" : p === "shift" ? "Shift" : ARROWS[p] ?? (p.length === 1 ? p.toUpperCase() : p[0]!.toUpperCase() + p.slice(1)))).join("+");
}

/** The arrow keys, as they read on a key cap. */
export const ARROWS: Record<string, string> = { arrowleft: "←", arrowright: "→", arrowup: "↑", arrowdown: "↓" };

/** A key string as the help reads it: "Ctrl+Z", "Space", "←". */
export function keyCap(k: string): string {
  return k.split("+").map((p) => (p === "ctrl" ? "Ctrl" : p === "shift" ? "Shift" : p === " " ? "Space" : ARROWS[p] ?? (p.length === 1 ? p.toUpperCase() : p[0]!.toUpperCase() + p.slice(1)))).join("+");
}

/**
 * Key presets for muscle memory brought from elsewhere (docs/UI_REFERENCE_STUDY.md §22). "Arena": Space passes
 * priority as in MTG Arena (and P still does); T alone taps. Tabletop Simulator's own keys mostly match already
 * (F turns a card over); its Tab pointer stays G here, because Tab moves keyboard focus.
 */
export const KEY_PRESETS: { id: "fyodor" | "arena"; label: string; keymap: Record<string, string[]> }[] = [
  { id: "fyodor", label: "Fyodor keys", keymap: {} },
  { id: "arena", label: "Arena keys (Space passes)", keymap: { pass: [" ", "p"], tap: ["t"] } },
];
