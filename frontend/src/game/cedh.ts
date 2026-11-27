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
