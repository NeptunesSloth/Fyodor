import type { PlayerView } from "../types/game";

export const MANA = ["W", "U", "B", "R", "G", "C"] as const;

/** The mana floating in a player's pool, one symbol each: the counted colours in WUBRGC order, then the remembered units. */
export function poolSymbols(p: Pick<PlayerView, "mana" | "mana_units"> | undefined): string[] {
  if (!p) return [];
  // (the server keeps snow as "S" too: any key it holds is in the pool, the six known ones first)
  const keys = [...MANA, ...Object.keys(p.mana ?? {}).filter((k) => !(MANA as readonly string[]).includes(k)).sort()];
  return [...keys.flatMap((c) => Array<string>(Math.max(0, p.mana?.[c] ?? 0)).fill(c)), ...(p.mana_units ?? []).map((u) => u.sym)];
}

/** Symbols as counts, in the order each first appears: R R G R -> [R, 3], [G, 1]. */
export function grouped(symbols: readonly string[]): [string, number][] {
  const n = new Map<string, number>();
  for (const s of symbols) n.set(s, (n.get(s) ?? 0) + 1);
  return [...n];
}
