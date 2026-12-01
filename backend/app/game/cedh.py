"""cEDH match mode: the fixed rules of a table that is a cEDH match (docs/superpowers/specs/2026-11-25-cedh-match-mode-design.md).

A cEDH match is chosen in the lobby and cannot change once it starts: d20 turn order, the Commander London mulligan, no take-backs
and a turn clock that stays on. The refusals and notices live here so the handlers and the views say the same words.
"""

from __future__ import annotations

from app.game.state import GameState
from app.game.turn_clock import ClockSettings

NO_TAKE_BACKS = "No take-backs: this is a cEDH match."
CLOCK_LOCKED = "The turn clock is part of this cEDH match."
NEEDS_AUTOMATION = "A cEDH match needs rules automation (Assisted or Full): the turn clock runs only with it."
D20_ONLY = "A cEDH match's first player is decided by d20."
ALWAYS_SHUFFLES = "A cEDH match always shuffles the libraries."
SUMMARY = "cEDH match: d20 turn order, Commander London mulligan, no take-backs, turn clock on"
NOTICE = "This is a cEDH match: d20 turn order, Commander London mulligan, no take-backs, turn clock on."
ORDER_NOTICE = "Turn order: everyone rolled a d20. The highest goes first, then around the table as seated."

# The clock's fields a cEDH match fixes (the grace period stays the host's to change).
LOCKED_CLOCK_FIELDS = ("on", "bank_seconds", "buffer_seconds", "at_zero")


def take_back_refusal(state: GameState) -> str | None:
    return NO_TAKE_BACKS if state.settings.cedh else None


def clock_refusal(state: GameState, old: ClockSettings | None, new: ClockSettings) -> str | None:
    if not state.settings.cedh:
        return None
    if not new.on:
        return CLOCK_LOCKED
    if old is not None and any(getattr(old, f) != getattr(new, f) for f in LOCKED_CLOCK_FIELDS):
        return CLOCK_LOCKED
    return None
