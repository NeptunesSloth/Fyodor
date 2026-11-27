/*
 * -- cEDH match -- the words of a cEDH table (docs/superpowers/specs/2026-11-25-cedh-match-mode-design.md). The first three are
 * the server's own (backend/app/game/cedh.py: SUMMARY, NO_TAKE_BACKS, CLOCK_LOCKED), copied verbatim so the table and the
 * server's refusals say the same thing.
 */

/** The badge's title: what a cEDH match fixes (the server's SUMMARY). */
export const CEDH_TITLE = "cEDH match: d20 turn order, Commander London mulligan, no take-backs, turn clock on";
export const NO_TAKE_BACKS = "No take-backs: this is a cEDH match.";
export const CLOCK_LOCKED = "The turn clock is part of this cEDH match.";
/** The reason line under a lobby setting a cEDH match fixes. */
export const CEDH_LOCK = "Part of the cEDH match.";

/*
 * Copy that differs at a cEDH table: a casual table promises Undo and calls the clock optional; at a cEDH match neither holds.
 */

/** The confirm before several cards (count > 1) or a commander (count 1) go to the graveyard. */
export function graveyardConfirm(count: number, cedh: boolean): string {
  const ask = `Put ${count > 1 ? `${count} cards` : "a commander"} into the graveyard?`;
  return cedh ? `${ask} ${NO_TAKE_BACKS}` : `${ask} Undo (Ctrl+Z) brings ${count > 1 ? "them" : "it"} back.`;
}

/** The hint under the host tools' Table section. */
export function deletedHint(cedh: boolean): string {
  const dice = "Dice objects arrive with the tabletop toys.";
  return cedh ? `${NO_TAKE_BACKS} What is deleted stays deleted. ${dice}` : `Undo (Ctrl+Z) restores anything deleted by mistake. ${dice}`;
}

/** The extras bag's footer. */
export function bagNote(cedh: boolean): string {
  return cedh
    ? `The bag never runs out. Each pull is a normal table action. ${NO_TAKE_BACKS}`
    : "The bag never runs out. Each pull is a normal table action, so Ctrl+Z takes it back.";
}

/** The footer of the host's turn clock section. */
export function clockHint(cedh: boolean): string {
  const how = "each player has a bank, and each decision first gets a short grace that isn't charged. At zero Fyodor makes the safest choice for them, or only shows 0:00. It never concedes for anyone.";
  return cedh ? `${CLOCK_LOCKED.slice(0, -1)}: ${how}` : `An optional clock for the whole game: ${how}`;
}
