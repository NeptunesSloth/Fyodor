import { viewsMenu } from "./bookmarks";
import { usePrefs } from "../state/prefs";
import { boardLayoutItem, cleanupMenu, selectMenu, tidyMyLands } from "./selection";
import type { MenuItem } from "../components/ContextMenu";
import { toast } from "../components/Toasts";
import { api } from "../services/api";
import { seatToken } from "../services/games";
import { SPECTATOR, type Action, type GameView } from "../types/game";
import { openImporter } from "./TableImporter";
import { perspective, useGame } from "../state/gameStore";
import { send } from "./actions";
import { resolveRenderer } from "../table3d/renderer";
import { COMBAT_FILTERS, type CombatFilter } from "./combatFilter";
import { keyLabel } from "./hotkeys";
import { dummyMenu } from "./targetDummy";
import { canConcede } from "./rules/intents";
import { askConfirm } from "../components/Prompt";

/** -- cEDH match -- why a menu item that would put an earlier state on the table is off (the server refuses it too). */
const CEDH_MENU_HINT = "no take-backs (cEDH)";

/** Whether the bar draws End game for this viewer (TopBar.tsx): the menu has it only when the bar does not. */
export const barHasEndGame = (view: GameView, isHost: boolean) =>
  (isHost || (view.game.mode === "lan" && view.viewer in view.game.seats)) && !view.game.practice;

type Row = Exclude<MenuItem, "separator">;
const section = (name: string, rows: (MenuItem | false)[]): Row[] => rows.filter((r): r is Row => !!r && r !== "separator").map((r) => ({ ...r, section: name }));

/** More: three sections (Game, Table, Settings), so it fits a 768 px window under its button. */
export function tableMenu(isHost: boolean): MenuItem[] {
  const s = useGame.getState();
  const v = s.view;
  const prefs = usePrefs.getState();
  const is3d = resolveRenderer(prefs.renderer) === "3d";
  const cedh = !!v?.game.settings.cedh;
  const seated = !!v && v.viewer !== SPECTATOR;
  return [
    ...section("Game", [
      { label: "Save game…", ...(cedh ? { disabled: true, hint: CEDH_MENU_HINT } : {}), onClick: () => s.openDialog("save") },
      { label: "Snapshots & history…", onClick: () => s.openDialog("history") },
      seated && { label: "Importer…", testid: "open-importer", hint: "find a card, place a deck", onClick: openImporter },
      !!v && canConcede(v, perspective(v, s.actingAs)) && { label: "Concede…", testid: "concede", onClick: () => s.openDialog("concede") },
      isHost && { label: "Host tools…", onClick: () => s.openDialog("host") },
      seated && soloMenu(isHost),
      isHost && !!v && !barHasEndGame(v, isHost) && { label: v.game.result_id ? "Game result…" : "End game…", onClick: () => s.openDialog("endgame") },
    ]),
    ...section("Table", [
      resolveRenderer("3d") === "3d" && { label: is3d ? "Switch to the 2D table" : "Switch to the 3D table", onClick: () => prefs.set({ renderer: is3d ? "2d" : "3d" }) },
      viewsMenu(),
      {
        label: "Layout",
        submenu: [
          boardLayoutItem(),
          ...(seated ? [{ label: "Tidy my lands", hint: "pile identical lands by your edge", onClick: tidyMyLands }] : []),
          { label: prefs.showTokenSources ? "Hide token sources" : "Show token sources", onClick: () => prefs.set({ showTokenSources: !prefs.showTokenSources }) },
          { label: prefs.hud === "full" ? "Hide counters & tools" : "Show counters & tools", kbd: keyLabel("hud", prefs.keymap) ?? undefined,
            onClick: () => prefs.set({ hud: prefs.hud === "full" ? "minimal" : "full" }) },
        ],
      },
      combatFilterItem(prefs.combatFilter, keyLabel("combat_filter", prefs.keymap)),
      seated && selectMenu(),
      seated && cleanupMenu(),
      {
        label: "Day / night",
        submenu: [
          { label: "Day", onClick: () => void send({ type: "set_day_night", value: "day" }) },
          { label: "Night", onClick: () => void send({ type: "set_day_night", value: "night" }) },
          { label: "Neither", onClick: () => void send({ type: "set_day_night", value: null }) },
        ],
      },
      seated && { label: "Tokens, counters and dice…", onClick: () => s.openDialog("extras", null) },
    ]),
    ...section("Settings", [
      { label: "Rules automation…", onClick: () => window.dispatchEvent(new Event("fyodor:automation")) },
      { label: "Appearance…", hint: "sleeves & playmat", onClick: () => s.openDialog("appearance") },
      { label: "Settings…", hint: "theme, sound, keys, profile", onClick: () => s.openDialog("settings") },
      {
        label: "Sync",
        submenu: [
          { label: "Resync my view", hint: "fetch a fresh copy from the host", onClick: () => s.conn?.resync() },
          { label: "Check sync with the host", hint: "compare this screen with the host's", onClick: () => void verifySync() },
        ],
      },
      { label: "Pod stats", hint: "new tab", onClick: () => window.open("#/stats", "_blank") },
    ]),
  ];
}

function combatFilterItem(filter: CombatFilter, key: string | null): MenuItem {
  return {
    label: "Combat filter",
    ...(key ? { kbd: key } : {}),
    submenu: COMBAT_FILTERS.map((f) => ({ label: `${f.id === filter ? "✓ " : ""}${f.label}`, onClick: () => usePrefs.getState().set({ combatFilter: f.id }) })),
  };
}

/** Compare the reconciled local view with a fresh one from the server; resync if they differ. */
async function verifySync(): Promise<void> {
  const s = useGame.getState();
  const local = s.view;
  if (!local) return;
  const token = seatToken(local.game.id);
  const q = local.game.mode === "local" ? `?viewer=${encodeURIComponent(local.viewer === "__omniscient__" ? "all" : local.viewer)}` : "";
  const fresh = await api.get<GameView>(`/games/${local.game.id}/view${q}`, token ? { "X-Seat-Token": token } : {});
  const strip = (v: GameView) => JSON.stringify({ ...v, log: v.log.length, game: { ...v.game, revision: 0, seats: 0 } });
  if (strip(fresh) === strip(useGame.getState().view ?? local)) toast(`In sync (revision ${fresh.game.revision ?? "?"})`);
  else {
    toast("This screen was out of date — resynced", "error");
    s.conn?.resync();
  }
}

function soloMenu(isHost: boolean): Row {
  const s = useGame.getState();
  const allowed = !!s.view?.game.settings.allow_test_objects;
  const cedh = !!s.view?.game.settings.cedh;
  const ask = async (title: string, body: string, confirm: string, action: Action) => {
    if (await askConfirm(title, { body, confirm, danger: true })) void send(action);
  };
  return {
    label: "Solo tools",
    submenu: [
      { label: "Spawn a card…", disabled: !allowed, hint: allowed ? "test object" : "off at this table", onClick: () => s.openDialog("spawn") },
      { label: "Reset my deck…", onClick: () => void ask("Reset my deck?", "Gather your cards back into your deck, remove your tokens, copies and test objects, reset life and shuffle.", "Reset my deck", { type: "reset_deck", draw: 7 }) },
      { label: "New opening hand", onClick: () => void send({ type: "mulligan" }) },
      ...dummyMenu(s.view, isHost, send), // -- target dummy -- add it / reset it (host)
      ...(isHost
        ? ([
            "separator",
            { label: "Restart game…", ...(cedh ? { disabled: true, hint: CEDH_MENU_HINT } : {}), onClick: () => void ask("Restart the game?", "Every deck is reset and the game goes back to turn 1.", "Restart", { type: "restart_game", draw: 7 }) },
            { label: allowed ? "Disallow test cards" : "Allow test cards", onClick: () => void send({ type: "configure", allow_test_objects: !allowed }) },
          ] as MenuItem[])
        : []),
    ],
  };
}
