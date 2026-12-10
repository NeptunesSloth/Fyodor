import type { LobbySeat } from "../types/game";

/**
 * Whether the host's Start game can be pressed: nothing blocks, or the one thing that does is the host's own Ready (the
 * server lists one line per claimed seat that is not ready, so a host with a deck who is not ready is always one of them).
 * The click then sends Ready and Start; the server still decides.
 */
export function hostCanStart(blockers: string[], me: LobbySeat | null): boolean {
  if (blockers.length === 0) return true;
  return !!me?.host && !!me.deck && !me.ready && blockers.length === 1;
}
