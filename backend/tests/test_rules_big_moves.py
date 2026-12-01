"""Big moves: an action the rules engine builds itself is never refused by a client's size limit.

A client's intent names at most 250 ids (``app/game/actions.py`` IdList): that bounds what a player may send. A step the engine works out
(a move, a renumber, a mana or damage step) can name every card of four libraries at once. Doomsday Excruciator ("each player exiles
all but the bottom six cards of their library face down") in a four-player game exiles over 300 cards; 406.3 / 708.5 then give each of
them a new id (one ``renumber`` step), and that step must be carried out, replayed and saved like any other.
Every scenario checks the replay, a save/load round trip, and that nobody can see the face-down cards.
"""

from __future__ import annotations

import json
import time

import pytest
from pydantic import ValidationError

from app.cards.importer import build_database
from app.game import actions as A
from app.game.factory import PlayerSetup, new_game
from app.game.history import History
from app.game.session import GameSession
from app.game.visibility import SPECTATOR
from tests.fixtures.cards import card, fixture_cards
from tests.game_helpers import act, deck, enable
from tests.test_rules_effects import replay_matches
from tests.test_rules_wave9b_exile_permission import answer, reloaded

EXTRA = [
    card('Doomsday Excruciator', set_code='tst', number='Z26', mana_cost='{B}{B}{B}{B}{B}{B}', cmc=6.0, type_line='Creature — Demon', oracle_text='Flying\nWhen this creature enters, if it was cast, each player exiles all but the bottom six cards of their library face down.\nAt the beginning of your upkeep, draw a card.', power='6', toughness='6', colors=['B'], color_identity=['B'], keywords=['Flying']),  # noqa: E501
]


@pytest.fixture()
def card_db(settings):
    settings.ensure_dirs()
    build_database([*fixture_cards(), *EXTRA], settings.cards_db_path, meta={"bulk_type": "test"})
    return settings.cards_db_path


def four_players(cards, library=98):
    setups = [PlayerSetup("Alice", cards=deck(cards, "Krenko, Mob Boss", [(1, "Doomsday Excruciator"), (library - 1, "Swamp")]))]
    setups += [PlayerSetup(n, cards=deck(cards, "Atraxa, Praetors' Voice", [(library, "Island")])) for n in ("Bob", "Cat", "Dan")]
    s = GameSession(enable(new_game(setups, shuffle=False, first_player=0)), cards=cards)
    act(s, "p1", type="pass_priority")  # → Alice's main phase
    return s


def test_a_client_still_names_at_most_250_cards():
    ids = [f"c{i}" for i in range(251)]
    with pytest.raises(ValidationError):
        A.parse_action({"type": "move", "card_ids": ids, "to": {"zone": "exile"}})
    with pytest.raises(ValidationError):
        A.parse_action({"type": "renumber", "card_ids": ids})
    with pytest.raises(ValidationError):
        A.parse_action({"type": "choose", "decision_id": "d1", "option_ids": ids})
    assert len(A.parse_action({"type": "renumber", "card_ids": ids}, engine=True).card_ids) == 251  # a step the engine built


def test_doomsday_excruciator_in_a_four_player_game_exiles_over_300_cards_face_down(cards):
    s = four_players(cards)
    doom = next(c for c in s.state.cards.values() if c.name == "Doomsday Excruciator")
    act(s, "p1", type="move", card_ids=[doom.id], to={"player": "p1", "zone": "hand"})
    act(s, "p1", type="add_mana", player="p1", mana={"B": 6})
    in_libraries = {cid: (s.state.cards[cid].name, s.state.cards[cid].card_id) for pid in ("p1", "p2", "p3", "p4")
                    for cid in s.state.zones[f"{pid}:library"]}
    started = time.perf_counter()
    act(s, "p1", type="cast_spell", card_id=doom.id)
    answer(s)
    took = time.perf_counter() - started
    exiled = [c for c in s.state.cards.values() if c.zone.endswith(":exile")]
    assert len(exiled) > 300 and all(c.face_down and c.unseen for c in exiled)  # 406.3
    for pid in ("p1", "p2", "p3", "p4"):
        assert len(s.state.zones[f"{pid}:library"]) == 6  # all but the bottom six
    assert not {c.id for c in exiled} & set(in_libraries)  # 406.3, 708.5: every one got a new id (the renumber step)
    for viewer in ("p1", "p2", "p3", "p4", SPECTATOR):  # nobody may look at them, not even the one who exiled them
        seen = s.view(viewer)["cards"]
        for c in exiled:
            shown = json.dumps(seen[c.id])
            assert c.name not in shown and c.card_id not in shown
    act(s, "p1", type="pass_priority")  # the game goes on
    assert s.state.rules.decision is None or s.state.rules.decision.player
    started = time.perf_counter()
    replay_matches(s)  # (every recorded step again, from the start)
    assert reloaded(s).state.model_dump(mode="json") == s.state.model_dump(mode="json")
    saved = History.from_dict(json.loads(json.dumps(s.history.to_dict())))  # a save file: the recorded steps are replayed as they load
    assert saved.rebuild().model_dump(mode="json") == s.state.model_dump(mode="json")
    replayed = time.perf_counter() - started
    print(f"\nresolve {took:.2f}s, replay + reload {replayed:.2f}s")
    assert took < 20 and replayed < 20
