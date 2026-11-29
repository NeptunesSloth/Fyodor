"""Steps the engine builds have a generous ceiling; a crafted save can't run unbounded lists; renumbering is linear.

A client's list names at most 250 ids (``app/game/actions.py`` IdList). A step the engine works out has no client limit (a 300-card exile), but
it still has a ceiling (``ENGINE_CAP``): a save or package from outside replays its recorded steps, and a crafted one must not run lists of
any length. A recorded step over the ceiling drops the undo history on load and the table loads from its saved state, as any unreadable
history does (app/storage/saves.py). Renumbering N cards (406.3, 708.5: new ids for face-down cards) is linear in N.
"""

from __future__ import annotations

import json
import time

import pytest
from pydantic import ValidationError

from app.game import actions as A
from app.game import ops
from app.game.factory import PlayerSetup, new_game
from app.game.history import History
from app.game.session import GameSession
from app.game.state import CardInstance
from app.storage.saves import load_payload
from tests.game_helpers import act, deck


def ids(n):
    return [f"c{i}" for i in range(n)]


def test_engine_steps_have_a_generous_ceiling_and_clients_keep_their_limit():
    assert A.ENGINE_CAP == 20_000  # (the crafted save below names 20,001 ids)
    assert len(A.parse_action({"type": "renumber", "card_ids": ids(A.ENGINE_CAP)}, engine=True).card_ids) == A.ENGINE_CAP
    with pytest.raises(ValidationError):
        A.parse_action({"type": "renumber", "card_ids": ids(A.ENGINE_CAP + 1)}, engine=True)
    with pytest.raises(ValidationError):
        A.parse_action({"type": "move", "card_ids": ids(A.ENGINE_CAP + 1), "to": {"zone": "exile"}}, engine=True)
    with pytest.raises(ValidationError):
        A.parse_action({"type": "renumber", "card_ids": ids(251)})  # (a client's: as before)


def test_the_ceiling_covers_the_largest_real_table():
    """The largest table the server seats (6 seats) with the largest deck a lobby takes (600 cards) fits several times over."""
    from app.game.handlers.dummy import MAX_SEATS
    from app.multiplayer.lobby import MAX_DECK_CARDS

    assert A.ENGINE_CAP >= 4 * MAX_SEATS * MAX_DECK_CARDS


def test_renumbering_many_cards_gives_new_ids_in_linear_time(monkeypatch):
    """The new ids for N cards: each is checked against a set of those given so far (it was a scan of them all: quadratic, about
    2.5 s here for 20,000 cards). The rewrite of the table's references, timed apart, is left out (``ops.rewrite``)."""
    state = new_game([PlayerSetup("Alice", cards=[]), PlayerSetup("Bob", cards=[])], shuffle=False)
    n = 20_000
    for i in range(n):
        state.cards[f"x{i}"] = CardInstance(id=f"x{i}", owner="p1", controller="p1", zone="p1:exile", name="Card")
    state.zones["p1:exile"] = [f"x{i}" for i in range(n)]

    def cards_only(v, mapping):  # (the card table's keys only: what renumber itself reads afterwards)
        if v is state.cards:
            items = [(mapping.get(k, k), x) for k, x in v.items()]
            v.clear()
            v.update(items)
        return v

    monkeypatch.setattr(ops, "rewrite", cards_only)
    started = time.perf_counter()
    mapping = ops.renumber(state, [f"x{i}" for i in range(n)])
    took = time.perf_counter() - started
    assert len(mapping) == n and len(set(mapping.values())) == n and not set(mapping.values()) & set(mapping)
    assert all(new in state.cards for new in mapping.values())
    assert took < 1, took


def table(cards, library=10):
    alice = deck(cards, "Krenko, Mob Boss", [(library, "Forest")])
    bob = deck(cards, "Atraxa, Praetors' Voice", [(10, "Island")])
    return GameSession(new_game([PlayerSetup("Alice", cards=alice), PlayerSetup("Bob", cards=bob)], shuffle=False), cards=cards)


def test_a_save_with_a_step_over_the_ceiling_loads_without_its_history(cards, monkeypatch):
    """A crafted save: its last recorded step renumbers more ids than the ceiling, and its table is the one that step would give (so
    nothing but the ceiling tells it apart). It loads from its saved table, without the undo history, and doesn't run the step."""
    s = table(cards)
    act(s, "p1", type="draw", count=1)
    history = s.history.to_dict()
    hand = list(s.state.zones["p1:hand"])
    crafted = {"type": "pass_priority", "actor": "p1", "r": [{"type": "renumber", "card_ids": [*hand, *ids(20_000)]}]}
    history["actions"].append(crafted)
    history["cursor"] = len(history["actions"])
    with monkeypatch.context() as m:  # (the table such a step gives, worked out with no ceiling)
        m.setattr(A, "ENGINE_CAP", 10**9)
        saved = History.from_dict(json.loads(json.dumps(history))).rebuild().model_dump(mode="json")
    assert saved != s.state.model_dump(mode="json")  # (the step renamed the drawn card)
    state, loaded = load_payload({"state": saved, "history": history})
    assert loaded is None  # the undo history is dropped
    assert state.model_dump(mode="json") == saved  # the table loads from its saved state
