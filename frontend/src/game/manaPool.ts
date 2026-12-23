import type { PlayerView } from "../types/game";

export const MANA = ["W", "U", "B", "R", "G", "C"] as const;

/** The mana floating in a player's pool, one symbol each: the counted colours in WUBRGC order, then the remembered units. */
export function poolSymbols(p: Pick<PlayerView, "mana" | "mana_units"> | undefined): string[] {
  if (!p) return [];
  return [...MANA.flatMap((c) => Array<string>(Math.max(0, p.mana?.[c] ?? 0)).fill(c)), ...(p.mana_units ?? []).map((u) => u.sym)];
}
