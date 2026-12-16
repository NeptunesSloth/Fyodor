import { useEffect, useRef, useState } from "react";
import { perspective, useGame } from "../state/gameStore";
import { usePrefs } from "../state/prefs";
import { SPECTATOR, type GameView } from "../types/game";
import { isOut } from "./outOfGame";
import { play } from "./sound";

/*
 * -- your turn -- Tabletop Simulator's turn prompt: as my turn starts, one line at the top of the table in my seat colour (with the
 * words: never colour alone) and the turn chime, gone in under a second and never in the way of a click. Only my own turn, at a LAN
 * table (a hot-seat table hands the screen over with its own "Pass to …" cover). Not on opening the game mid-turn.
 */

const SHOW_MS = 900;

/** The turn this banner announces to `me` (a key that changes with each such turn, the words, the seat colour), or null. */
export function turnBanner(view: GameView | null, me: string): { key: string; text: string; color?: string } | null {
  if (!view || view.viewer === SPECTATOR || (view.pregame && !view.pregame.finished) || view.game.night?.result) return null;
  const active = view.players.find((p) => p.id === view.turn.active_player);
  if (!active) return null;
  if (view.game.mode !== "lan" || active.id !== me || isOut(view, me)) return null;
  return { key: `${view.game.id}:${view.turn.number}:${active.id}`, text: "Your turn", color: active.color };
}

export function TurnBanner() {
  const read = (s: { view: GameView | null; actingAs: string | null }) => turnBanner(s.view, s.view ? perspective(s.view, s.actingAs) : "");
  const key = useGame((s) => read(s)?.key ?? null); // (a string: a fresh object from a selector would render forever)
  const seen = useRef<string | null | undefined>(undefined);
  const [shown, setShown] = useState<{ text: string; color?: string } | null>(null);
  useEffect(() => {
    const first = seen.current === undefined; // (the game as I opened it: a turn already under way isn't announced)
    seen.current = key;
    const now = read(useGame.getState());
    if (first || !now) return;
    setShown({ text: now.text, color: now.color });
    // (in the background the turn alert plays it: game/turnAlert.ts)
    if (usePrefs.getState().turnAlert && !document.hidden && document.hasFocus()) play("turn");
    const t = window.setTimeout(() => setShown(null), SHOW_MS);
    return () => window.clearTimeout(t);
  }, [key]);
  if (!shown) return null;
  return <p className="turn-banner" role="status" data-testid="turn-banner" style={{ ["--seat" as string]: shown.color }}>{shown.text}</p>;
}
