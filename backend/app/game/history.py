"""Undo/redo by deterministic replay.

``History`` keeps the base state, every resolved action, a cursor, and periodic snapshots.
Undo rebuilds the state at ``cursor - 1`` from the nearest snapshot and replays the
remaining actions; because every action carries its resolved randomness (shuffle order,
dice, new ids) the rebuilt state is identical to the original, including library order.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from app.game import engine
from app.game.actions import Action, parse_recorded
from app.game.errors import ActionError
from app.game.state import GameState

log = logging.getLogger(__name__)

SNAPSHOT_EVERY = 20


class History:
    def __init__(self, base: GameState, *, limit: int = 500) -> None:
        self.limit = max(SNAPSHOT_EVERY * 2, limit)
        self.base_seq = base.seq
        self.base: dict[str, Any] = base.model_dump(mode="json")
        self.actions: list[Action] = []
        self.cursor = 0  # number of actions currently applied (relative to base)
        self.snapshots: dict[int, dict[str, Any]] = {}
        # Told about every change (do / undo / redo), e.g. the crash-recovery journal.
        self.listener: Callable[[str, Action | None], None] | None = None

    def _notify(self, kind: str, action: Action | None) -> None:
        if self.listener is not None:
            try:
                self.listener(kind, action)
            except Exception:  # noqa: BLE001 - recording must never break play; it is logged loudly
                log.exception("History listener failed")

    # -- recording -------------------------------------------------------------------
    def record(self, action: Action, state_after: GameState) -> None:
        """Remember an action that has just been applied successfully."""
        if self.cursor < len(self.actions):
            del self.actions[self.cursor :]
            self.snapshots = {k: v for k, v in self.snapshots.items() if k <= self.cursor}
        self.actions.append(action)
        self.cursor += 1
        if self.cursor % SNAPSHOT_EVERY == 0:
            self.snapshots[self.cursor] = state_after.model_dump(mode="json")
        if len(self.actions) > self.limit:
            self._trim()
        self._notify("do", action)

    def _trim(self) -> None:
        """Drop the oldest actions, re-basing on a snapshot."""
        keep_from = min((k for k in self.snapshots if k >= len(self.actions) - self.limit), default=None)
        if keep_from is None or keep_from == 0:
            return
        self.base = self.snapshots[keep_from]
        self.base_seq = int(self.base["seq"])
        self.actions = self.actions[keep_from:]
        self.cursor -= keep_from
        self.snapshots = {k - keep_from: v for k, v in self.snapshots.items() if k > keep_from}

    # -- navigation ------------------------------------------------------------------
    @property
    def can_undo(self) -> bool:
        return self.cursor > 0

    @property
    def can_redo(self) -> bool:
        return self.cursor < len(self.actions)

    def state_at(self, position: int) -> GameState:
        if not 0 <= position <= len(self.actions):
            raise ActionError("No such history position")
        start = max((k for k in self.snapshots if k <= position), default=0)
        state = GameState.model_validate(self.snapshots[start] if start else self.base)
        for action in self.actions[start:position]:
            engine.apply(state, action)
        return state

    def undo(self) -> tuple[GameState, Action]:
        if not self.can_undo:
            raise ActionError("Nothing to undo")
        undone = self.actions[self.cursor - 1]
        self.cursor -= 1
        state = self.state_at(self.cursor)
        self._notify("undo", None)
        return state, undone

    def undo_to(self, position: int) -> tuple[GameState, list[Action]]:
        """-- undo back to here -- take back every action after ``position`` with one replay (undoing them one at a time replays
        once per action, which is slow on a big board). The listener hears one "undo" per action, as if they had been undone in
        turn, so the crash journal replays it the same way."""
        if not 0 <= position < self.cursor:
            raise ActionError("Nothing to undo back to there")
        undone = self.actions[position:self.cursor]
        state = self.state_at(position)
        self.cursor = position
        for _ in undone:
            self._notify("undo", None)
        return state, undone

    def redo(self, current: GameState) -> tuple[GameState, Action]:
        if not self.can_redo:
            raise ActionError("Nothing to redo")
        action = self.actions[self.cursor]
        engine.apply(current, action)
        self.cursor += 1
        if self.cursor % SNAPSHOT_EVERY == 0:
            self.snapshots[self.cursor] = current.model_dump(mode="json")
        self._notify("redo", None)
        return current, action

    def rebuild(self) -> GameState:
        """Recover the current state (used after a failed, partially applied action)."""
        return self.state_at(self.cursor)

    # -- persistence -----------------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        return {
            "base": self.base,
            "actions": [a.model_dump(mode="json") for a in self.actions],
            "cursor": self.cursor,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any], *, limit: int = 500, objects: int = 0) -> History:
        """``objects``: the objects on the table this history leads to (a save's own table), which with the base table's bounds what the
        server filled into a recorded action (``parse_recorded``)."""
        base = GameState.model_validate(data["base"])
        history = cls(base, limit=limit)
        objects = max(objects, len(base.cards))
        history.actions = [parse_recorded(a, objects=objects) for a in data.get("actions", [])]  # (-- engine-sized recorded fields --)
        history.cursor = max(0, min(int(data.get("cursor", len(history.actions))), len(history.actions)))
        # Rebuild snapshots lazily by replaying once.
        state = GameState.model_validate(history.base)
        for i, action in enumerate(history.actions, start=1):
            engine.apply(state, action)
            if i % SNAPSHOT_EVERY == 0:
                history.snapshots[i] = state.model_dump(mode="json")
        # -- gaps G2 (playtest 3c) -- and the table the replay ends on, when that is where the save stood: loading a save asks for exactly
        # that table next (saves.load_payload: state_at(cursor), compared with the saved table), which replayed every action since the
        # last snapshot a second time (a whole Repeat of hundreds of iterations, when fewer than SNAPSHOT_EVERY actions were recorded).
        if history.actions and history.cursor == len(history.actions) and history.cursor not in history.snapshots:
            history.snapshots[history.cursor] = state.model_dump(mode="json")
        return history
