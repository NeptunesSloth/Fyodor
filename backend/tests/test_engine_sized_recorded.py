"""What the server fills into a client's action is engine-sized; what the client sent keeps the client's limits.

A manual Cascade (702.85a) whose library holds more than 250 cards and no hit exiles them all: the exile move the server fills in
(``DigData.move``) is engine-sized, and is read back so when a save loads (``parse_recorded``: only the server-filled ``r`` of a recorded
action is engine-sized; the client's own fields of the same action keep the client limit). Every scenario checks the replay and a save/load
round trip.
"""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from app.game import actions as A
from app.game.factory import PlayerSetup, new_game
from app.game.history import History
from app.game.session import GameSession
from app.storage.saves import load_payload
from tests.game_helpers import act, deck
from tests.test_rules_effects import replay_matches
from tests.test_rules_wave9b_exile_permission import reloaded


def ids(n):
    return [f"c{i}" for i in range(n)]


def table(cards, library=10):
    alice = deck(cards, "Krenko, Mob Boss", [(library, "Forest")])
    bob = deck(cards, "Atraxa, Praetors' Voice", [(10, "Island")])
    return GameSession(new_game([PlayerSetup("Alice", cards=alice), PlayerSetup("Bob", cards=bob)], shuffle=False), cards=cards)


def test_a_manual_cascade_through_more_than_250_cards_with_no_hit(cards):
    s = table(cards, library=300)
    lib = list(s.state.zones["p1:library"])
    assert len(lib) > A.MAX_OPTION_IDS
    act(s, "p1", type="cascade", below=3)  # (only lands: no hit, the whole library is exiled, 702.85a)
    assert not s.state.zones["p1:library"] and all(s.state.cards[c].zone == "p1:exile" for c in lib)
    replay_matches(s)
    assert reloaded(s).state.model_dump(mode="json") == s.state.model_dump(mode="json")
    saved = json.loads(json.dumps(s.history.to_dict()))  # a save file: the recorded cascade, with its 300-card move, is read back
    assert History.from_dict(saved).rebuild().model_dump(mode="json") == s.state.model_dump(mode="json")
    state, loaded = load_payload({"state": s.state.model_dump(mode="json"), "history": saved})
    assert loaded is not None and state.model_dump(mode="json") == s.state.model_dump(mode="json")


def test_what_a_client_sends_keeps_the_client_limit_even_where_the_server_fills_a_field():
    move = {"type": "move", "card_ids": ids(251), "to": {"zone": "exile"}}
    cascade = {"type": "cascade", "below": 3, "r": {"count": 251, "hit": False, "move": move}}
    with pytest.raises(ValidationError):
        A.parse_action(cascade)  # (a client never fills ``r``: resolve() wipes it; it is parsed with the client's limits all the same)
    with pytest.raises(ValidationError):
        A.parse_action(move)
    recorded = A.parse_recorded(cascade)  # a recorded action read back from a save: the server's own ``r`` is engine-sized
    assert len(recorded.r.move.card_ids) == 251
    with pytest.raises(ValidationError):
        A.parse_recorded(move)  # (a recorded move the client asked for: its own ids, client-sized as when it was sent)
    with pytest.raises(ValidationError):
        A.parse_recorded({**cascade, "player": "x" * 500})  # (the client's own fields of the same action: as validated before)
