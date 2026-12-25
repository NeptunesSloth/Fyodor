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

/** What the banner has seen: the game on screen and the latest turn of mine in it. */
export interface Seen { game: string | null; turn: number }

/**
 * Is this a turn of mine to announce? Not the game as I opened it (or switched to it) with my turn under way, and not a
 * turn I was already told about (Undo back into it). `key` is turnBanner's, null when it isn't my turn.
 */
export function announces(seen: Seen | undefined, game: string | null, key: string | null): { announce: boolean; seen: Seen } {
  const turn = key ? Number(key.split(":")[1]) : -1;
  if (!seen || seen.game !== game) return { announce: false, seen: { game, turn } };
  if (turn <= seen.turn) return { announce: false, seen };
  return { announce: true, seen: { game, turn } };
}

export function TurnBanner() {
  const read = (s: { view: GameView | null; actingAs: string | null }) => turnBanner(s.view, s.view ? perspective(s.view, s.actingAs) : "");
  const key = useGame((s) => read(s)?.key ?? null); // (a string: a fresh object from a selector would render forever)
  const game = useGame((s) => s.view?.game.id ?? null);
  const seen = useRef<Seen | undefined>(undefined);
  const [shown, setShown] = useState<{ text: string; color?: string } | null>(null);
  useEffect(() => {
    const next = announces(seen.current, game, key);
    seen.current = next.seen;
    const now = read(useGame.getState());
    if (!next.announce || !now) return;
    setShown({ text: now.text, color: now.color });
    // (in the background the turn alert plays it: game/turnAlert.ts)
    if (usePrefs.getState().turnAlert && !document.hidden && document.hasFocus()) play("turn");
    const t = window.setTimeout(() => setShown(null), SHOW_MS);
    return () => window.clearTimeout(t);
  }, [key, game]);
  if (!shown) return null;
  return <p className="turn-banner" role="status" data-testid="turn-banner" style={{ ["--seat" as string]: shown.color }}>{shown.text}</p>;
}
