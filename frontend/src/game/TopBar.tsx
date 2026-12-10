import { usePrefs } from "../state/prefs";
import { openMenu } from "../components/ContextMenu";
import { barHasEndGame, tableMenu } from "./topBarMenu";
import { api } from "../services/api";
import { seatToken } from "../services/games";
import { useIsHost } from "./HostTools";
import { fetchHistory, historyText } from "./HistoryDialog";
import { useGame } from "../state/gameStore";
import { OMNISCIENT, SPECTATOR } from "../types/game";
import { UNDO_POLICIES, undoActor, undoMode, undoRefusal } from "./undoPolicy";
import { AutomationHud } from "./rules/RulesHud";
import { BotSpeed } from "./BotSpeed";
import { BoardPressure } from "./TokenMathDialog";
import { COMBAT_FILTERS, cycleCombatFilter, type CombatFilter } from "./combatFilter";
import { send } from "./actions";
import { keyLabel } from "./hotkeys";
import { Icon } from "../components/Icon";
import { toastError } from "../components/Toasts";
import { TurnRecap } from "./TurnRecap";
import { SharedChip } from "./InternetInvite";
import { useTunnelState } from "../services/share";
import { CedhChip } from "./CedhChip";

export function TopBar() {
  const tunnel = useTunnelState(); // (the LAN room code is no use to a friend on the invite link)
  const view = useGame((s) => s.view);
  const status = useGame((s) => s.status);
  const actingAs = useGame((s) => s.actingAs);
  const { undo, redo, openDialog, setViewer, setActingAs } = useGame.getState();
  const isHost = useIsHost();
  const filter = usePrefs((s) => s.combatFilter);
  const keymap = usePrefs((s) => s.keymap);
  if (!view) return null;
  const teach = new URLSearchParams(location.hash.split("?")[1]).get("from") === "teach"; // a "Try it" table from Teach Fyodor
  const local = view.game.mode === "local";
  const dayNight = view.table.day_night;
  // -- undo policy (gap 3) -- the host's undo setting: dim what this player may not take back, and say why
  const me = undoActor(view, actingAs);
  // -- quick undo request -- an undo that must ask the table reads "Ask to undo" (the server says when, and why)
  const mode = undoMode(view, me);
  const asks = mode.kind === "ask" || mode.kind === "waiting";
  const undoWhy = mode.kind === "refused" || mode.kind === "waiting" ? mode.why : null;
  const redoWhy = view.game.can_redo ? undoRefusal(view, me, "redo") : null;
  const policy = UNDO_POLICIES.find((p) => p.id === view.game.settings.undo_policy && p.id !== "everyone");
  const note = policy ? ` · undo: ${policy.label.toLowerCase()}` : "";
  const what = view.game.undo_label ? `Undo: ${view.game.undo_label}` : "Undo"; // -- clearer undo -- names what it takes back
  return (
    <header className="game-top">
      {teach ? (
        <a className="brand back-link" href="#/teach" aria-label="Back to Teach Fyodor" title="Back to Teach Fyodor">← <span className="bl-word">Teach Fyodor</span></a>
      ) : (
        <a className="brand back-link" href="#/play" aria-label="Back to Play" title="Back to Play">← <span className="bl-word">Play</span></a>
      )}
      <div className="game-title">
        <b title={view.game.name} style={{ minWidth: `min(12ch, ${view.game.name.length}ch)` }}>{view.game.name}</b>{/* (-- sweep B -- a crowded bar shortens it: the whole name on hover) */}
        {view.game.mode === "lan" && view.game.code && tunnel === false && <span className="room-code" title="Room code for other players"><span className="room-word">Room </span>{view.game.code}</span>}
        {view.game.shared && <SharedChip />}
        {view.game.settings.cedh && <CedhChip />}
        {status !== "open" && <span className={`status ${status}`}>{status === "reconnecting" ? "Reconnecting…" : status}</span>}
      </div>
      <span className="spacer" />
      {/* what the rules engine does, and Concede: in the bar, not over the last seat's plaque */}
      <BoardPressure />
      <AutomationHud />
      <BotSpeed />
      <TurnRecap />{/* (fixed by the turn dial, beside it or above it on the 3D table: mounted here, where it is always on the game screen) */}
      {dayNight && (
        // -- day and night -- a sun or a moon and the word, never colour alone; a click cycles day → night → neither
        <button className={`tt-btn ghost daynight ${dayNight}`} data-testid="day-night"
          aria-label={`It is ${dayNight}. Click for: ${dayNight === "day" ? "night" : "neither day nor night"}`}
          title={`It is ${dayNight} (CR 726). Click for: ${dayNight === "day" ? "night" : "neither"}`}
          onClick={() => void send({ type: "set_day_night", value: dayNight === "day" ? "night" : null })}>
          <Icon name={dayNight === "day" ? "sun" : "moon"} size={14} /> {dayNight === "day" ? "Day" : "Night"}
        </button>
      )}
      {filter !== "off" && <CombatFilterButton filter={filter} hotkey={keyLabel("combat_filter", keymap)} />}{/* (off: More, Combat filter, or its key) */}
      <span className="tt-split" role="group" aria-label="Undo and redo">
        <button className="tt-btn ghost" disabled={!view.game.can_undo} aria-disabled={undoWhy ? true : undefined} data-testid="undo"
          aria-label={asks ? `Ask to undo${view.game.undo_label ? `: ${view.game.undo_label}` : ""}` : what}
          onClick={() => void undo()} title={undoWhy ?? (mode.kind === "ask" ? `${mode.why} Ask the table (Ctrl+Z)` : `${what} (Ctrl+Z)${note}`)}>
          {asks ? "Ask to undo" : "Undo"}
        </button>
        <button className="tt-btn ghost undo-more" disabled={!view.game.can_undo || !!undoWhy || asks} aria-label="Undo back to a recent action"
          title={undoWhy ?? (asks ? "The last action needs the table's approval first" : "Undo back to a recent action")} onClick={(e) => void recentMenu(e)}>▾</button>
        <button className="tt-btn ghost" disabled={!view.game.can_redo} aria-disabled={redoWhy ? true : undefined}
          onClick={() => void redo()} title={redoWhy ?? `Redo (Ctrl+Shift+Z)${note}`}>Redo</button>
      </span>
      {local && (
        <label className="seat-switch" title="Hot-seat: whose view to show">
          View
          <select value={view.viewer} onChange={(e) => setViewer(e.target.value === "all" ? OMNISCIENT : e.target.value)}>
            {view.players.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
            <option value={OMNISCIENT}>Open table</option>
            <option value={SPECTATOR}>Spectator</option>
          </select>
        </label>
      )}
      {local && !(view.viewer in view.game.seats) && (
        <label className="seat-switch" title="Actions are performed as this player">
          Act as
          <select value={actingAs ?? ""} onChange={(e) => setActingAs(e.target.value)}>
            {view.players.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </select>
        </label>
      )}
      <button className="tt-btn ghost" onClick={() => openDialog("help")} title="How to play, controls and shortcuts (?)">Help</button>
      <button className="tt-btn ghost" data-testid="table-menu" aria-label="More" title="Save, load, tools and settings" onClick={(e) => openMenu({ below: e.currentTarget, detail: e.detail }, tableMenu(isHost))}>More</button>
      {/* kept apart from Undo: ending the game is not a slip of the hand */}
      {barHasEndGame(view, isHost) && (
        <button className="tt-btn ghost" data-testid="end-game" onClick={() => openDialog("endgame")} title={isHost ? "Record who won" : "Propose ending the game"}>
          {view.game.result_id ? "Result ✓" : "End game"}
        </button>
      )}
    </header>
  );
}

/** -- combat filter -- (game/combatFilter.ts) its mode in words beside a mark, so it never reads by color alone; a click cycles it. */
function CombatFilterButton({ filter, hotkey }: { filter: CombatFilter; hotkey: string | null }) {
  const f = COMBAT_FILTERS.find((x) => x.id === filter) ?? COMBAT_FILTERS[0]!;
  const next = COMBAT_FILTERS[(COMBAT_FILTERS.indexOf(f) + 1) % COMBAT_FILTERS.length]!;
  return (
    <button className={`tt-btn ghost combat-filter ${filter}`} data-testid="combat-filter" aria-pressed={filter !== "off"} onClick={cycleCombatFilter}
      aria-label={`Combat filter: ${f.label}. Next: ${next.label}`} title={`Combat filter: ${f.label}. Click for: ${next.label}${hotkey ? ` (${hotkey})` : ""}`}>
      <Icon name="swords" size={13} /> {f.short}
    </button>
  );
}

/** The last few actions, newest first; picking one undoes everything back to and including it, at once (the server's undo back to here:
 * the table's undo setting decides for each of them, and a refusal says why). */
async function recentMenu(e: React.MouseEvent) {
  const at = { clientX: Math.min(e.clientX, window.innerWidth - 440), clientY: e.clientY }; // (long lines: kept on screen)
  const s = useGame.getState();
  if (!s.view) return;
  const items = await fetchHistory(s.view).catch(() => []);
  const live = items.filter((it) => !it.undone).slice(0, 10);
  openMenu(at, live.length ? live.map((it, i) => ({
    label: historyText(it),
    hint: i ? `Undo ${i + 1} actions` : "Undo this action",
    onClick: () => {
      const v = useGame.getState().view!;
      const t = seatToken(v.game.id);
      const as = v.game.mode === "local" ? useGame.getState().actingAs : null;
      return api.post(`/games/${v.game.id}/history/${it.position - 1}/undo`, { as }, t ? { "X-Seat-Token": t } : {}).then(() => undefined, toastError);
    },
  })) : [{ label: "Nothing to undo", disabled: true }], "Undo back to…");
}
