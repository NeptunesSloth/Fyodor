/**
 * Settings page helpers: its sections (one list for the headings and the side index) and how a key combo reads on a keycap.
 */

export interface SettingsSection {
  id: string;
  title: string;
  /** One line under the heading: what the section is for. */
  blurb: string;
  /** Only on the host computer (the one running Fyodor). */
  hostOnly?: boolean;
  /** Acts on the host computer for the whole pod, not on this browser (listed under "On the host computer"). */
  host?: true;
}

export const SETTINGS_SECTIONS: SettingsSection[] = [
  { id: "st-theme", title: "Table theme", blurb: "Each theme is a Magic plane: its table, lighting, props, ambient sound and accent colours. Cards and prompts always look the same." },
  { id: "st-table", title: "Table & 3D", blurb: "Which table this screen draws, and how much it draws." },
  { id: "st-hand", title: "Cards & hand", blurb: "Small helps while you play." },
  { id: "st-sound", title: "Sound", blurb: "Volumes for this screen only." },
  { id: "st-alerts", title: "Alerts & pings", blurb: "What other players can send you, and how the table calls you when it waits on you." },
  { id: "st-profile", title: "Profile", blurb: "Who you are at the table. Kept in this browser: there are no accounts." },
  { id: "st-display", title: "Display & accessibility", blurb: "Size, contrast and motion." },
  { id: "st-keys", title: "Keys", blurb: "Click a key, then press the new one. Esc keeps the old key." },
  { id: "card-data", title: "Card database", blurb: "The cards Fyodor knows, kept on the host computer so it plays offline.", host: true },
  { id: "backups", title: "Backup & restore", blurb: "Decks, saves, live tables, pod stats, macros and custom sleeves and playmats.", host: true },
  { id: "st-share", title: "Deck sharing", blurb: "Let friends on this network browse and copy your decks.", hostOnly: true, host: true },
  { id: "st-update", title: "Update Fyodor", blurb: "Install a newer Fyodor from an update zip, on a computer without Internet too.", hostOnly: true, host: true },
  { id: "st-diag", title: "Diagnostics", blurb: "A troubleshooting file for when something goes wrong.", hostOnly: true, host: true },
];

/** The sections shown on this computer, in page order. */
export function settingsSections(host: boolean): SettingsSection[] {
  return SETTINGS_SECTIONS.filter((s) => host || !s.hostOnly);
}

export function sectionById(id: string): SettingsSection {
  const s = SETTINGS_SECTIONS.find((x) => x.id === id);
  if (!s) throw new Error(`No settings section ${id}`);
  return s;
}

/**
 * The section the side index marks while reading: the last one (in page order) whose heading has scrolled up past the
 * reading line, so a long section above (Keys) lets go as soon as the next one (Card database) reaches the line.
 * At the bottom of the page the last section is marked, since it can never reach the line. `tops` are the sections'
 * top edges in viewport pixels (null: not on the page).
 */
export function activeSection(order: string[], tops: ReadonlyArray<number | null>, line: number, atBottom: boolean): string {
  const present = order.filter((_, i) => tops[i] != null);
  if (present.length === 0) return order[0] ?? "";
  if (atBottom) return present[present.length - 1]!;
  let pick = present[0]!;
  order.forEach((id, i) => {
    const top = tops[i];
    if (top != null && top <= line) pick = id;
  });
  return pick;
}

const KEY_NAMES: Record<string, string> = {
  " ": "Space",
  escape: "Esc",
  delete: "Delete",
  backspace: "Backspace",
  enter: "Enter",
  tab: "Tab",
  home: "Home",
  end: "End",
  pageup: "Page Up",
  pagedown: "Page Down",
  arrowup: "↑",
  arrowdown: "↓",
  arrowleft: "←",
  arrowright: "→",
  ctrl: "Ctrl",
  shift: "Shift",
  alt: "Alt",
  meta: "Meta",
};

/** A combo from the key table ("ctrl+shift+z", " ") as the keycaps it is pressed with: ["Ctrl", "Shift", "Z"], ["Space"]. */
export function keyCaps(combo: string): string[] {
  const caps: string[] = [];
  let rest = combo;
  for (;;) {
    const m = /^(ctrl|shift|alt|meta)\+(?=.)/.exec(rest);
    if (!m) break;
    caps.push(KEY_NAMES[m[1]!]!);
    rest = rest.slice(m[0].length);
  }
  caps.push(KEY_NAMES[rest] ?? (rest.length === 1 ? rest.toUpperCase() : rest.charAt(0).toUpperCase() + rest.slice(1)));
  return caps;
}

/** The same combo in words, for a screen reader ("Ctrl+Shift+Z"). */
export const keyWords = (combo: string) => keyCaps(combo).join("+");
