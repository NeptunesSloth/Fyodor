"""Steps the engine builds have a generous ceiling; a crafted save can't run unbounded lists; renumbering is linear.

A client's list names at most 250 ids (``app/game/actions.py`` IdList). A step the engine works out has no client limit (a 300-card exile), but
it is bounded by its table: the larger of ``ENGINE_CAP`` and the objects on the table it is built for or replayed on. A live table is never
refused (a wipe of more tokens than the ceiling), and a save or package from outside, which replays its recorded steps, can't run a list
longer than its table: such a step drops the undo history on load and the table loads from its saved state, as any unreadable history does
(app/storage/saves.py). Renumbering N cards (406.3, 708.5: new ids for face-down cards) is linear in N.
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


def renumber_cpu(n):
    """CPU seconds (not wall-clock: other work on the machine doesn't count) to renumber n cards' ids, the rewrite of every reference
    included; the best of three."""
    best = None
    for _ in range(3):
        state = new_game([PlayerSetup("Alice", cards=[]), PlayerSetup("Bob", cards=[])], shuffle=False)
        for i in range(n):
            state.cards[f"x{i}"] = CardInstance(id=f"x{i}", owner="p1", controller="p1", zone="p1:exile", name="Card", note=f"x{i}")
        state.zones["p1:exile"] = [f"x{i}" for i in range(n)]
        started = time.process_time()
        mapping = ops.renumber(state, [f"x{i}" for i in range(n)])
        took = time.process_time() - started
        assert len(mapping) == n and len(set(mapping.values())) == n and not set(mapping.values()) & set(mapping)
        assert state.zones["p1:exile"] == [mapping[f"x{i}"] for i in range(n)] and all(new in state.cards for new in mapping.values())
        assert all(state.cards[mapping[f"x{i}"]].note == f"x{i}" for i in range(0, n, 997))  # (what players typed is never rewritten)
        best = took if best is None else min(best, took)
    return best


def test_renumbering_many_cards_takes_linear_time():
    """Renumbering N cards (the new ids and the rewrite of every reference to them) grows with N, not N squared: ten times the cards
    take well under a hundred times as long (each new id was checked against all those given so far, and the rewrite tried every old
    id on every string: both quadratic). CPU time and a wide margin, so a loaded machine can't fail it."""
    small, big = renumber_cpu(2_000), renumber_cpu(20_000)
    assert big < 30 * small + 0.5, (small, big)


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


def test_a_wipe_of_more_objects_than_the_ceiling_is_never_refused(cards, monkeypatch):
    """A live step names the table's own objects, so it is bounded by the table, not by a fixed ceiling: with the ceiling lowered to 260,
    Day of Judgment destroys 300 Insect tokens in one move (it was refused: more than 20,000 separate tokens, made 256 at a time by many
    creations, could never be wiped). The recorded step replays, reloads, and a save with it loads with its undo history (the loaded
    table has that many objects)."""
    from tests.test_rules_effects import replay_matches
    from tests.test_rules_wave9b_exile_permission import build, put, reloaded

    monkeypatch.setattr(A, "ENGINE_CAP", 260)
    s = build(cards, p1=["Day of Judgment"])
    insect = {"name": "Insect", "type_line": "Token Creature — Insect", "power": "1", "toughness": "1", "colors": ["G"]}
    for _ in range(3):
        act(s, "p1", type="create_token", player="p1", token=insect, count=100, stacked=False)
    tokens = [c.id for c in s.state.cards.values() if c.name == "Insect" and c.zone == "p1:battlefield"]
    assert len(tokens) == 300 > A.ENGINE_CAP
    wrath = put(s, "Day of Judgment", "hand")
    act(s, "p1", type="add_mana", player="p1", mana={"W": 4})
    act(s, "p1", type="cast_spell", card_id=wrath.id)
    for _ in range(6):
        if not s.state.zones.get("stack"):
            break
        act(s, s.state.rules.priority, type="pass_priority")
    assert not [c for c in s.state.cards.values() if c.name == "Insect" and c.zone == "p1:battlefield"]  # all destroyed
    replay_matches(s)
    assert reloaded(s).state.model_dump(mode="json") == s.state.model_dump(mode="json")
    saved = json.loads(json.dumps(s.history.to_dict()))
    state, loaded = load_payload({"state": s.state.model_dump(mode="json"), "history": saved})
    assert loaded is not None and state.model_dump(mode="json") == s.state.model_dump(mode="json")
    assert loaded.rebuild().model_dump(mode="json") == s.state.model_dump(mode="json")


def test_a_recorded_step_bigger_than_its_table_is_still_refused(monkeypatch):
    """The bound is the table's own size: a step naming more objects than the table has and more than the ceiling still fails to
    validate (a save drops its history), whatever the table."""
    monkeypatch.setattr(A, "ENGINE_CAP", 260)
    assert len(A.parse_action({"type": "renumber", "card_ids": ids(300)}, engine=True, objects=300).card_ids) == 300
    with pytest.raises(ValidationError):
        A.parse_action({"type": "renumber", "card_ids": ids(301)}, engine=True, objects=300)
    with pytest.raises(ValidationError):
        A.parse_action({"type": "renumber", "card_ids": ids(261)}, engine=True)
    move = {"type": "move", "card_ids": ids(300), "to": {"zone": "exile"}}
    cascade = {"type": "cascade", "below": 3, "r": {"count": 300, "hit": False, "move": move}}
    assert len(A.parse_recorded(cascade, objects=300).r.move.card_ids) == 300  # (a save's server-filled move: its table's size)
    with pytest.raises(ValidationError):
        A.parse_recorded(cascade, objects=299)
    with pytest.raises(ValidationError):
        A.parse_action({"type": "renumber", "card_ids": ids(251)}, objects=10**6)  # (a client's: as before, whatever the table)


def test_rewriting_ids_keeps_every_other_word():
    """ops.rewrite replaces a card id wherever it is a whole word (also inside an object id or a ‹granter#…› reference), never inside a
    longer word; the same as the one pattern of every old id it used (ids of letters, digits and underscores now go one look-up per word)."""
    import re

    def reference(text, mapping):
        pattern = re.compile(r"(?<![0-9A-Za-z_])(" + "|".join(re.escape(o) for o in mapping) + r")(?![0-9A-Za-z_])")
        return pattern.sub(lambda m: mapping[m.group(1)], text)

    text = "abc abcd xabc abc.2 ‹granter#abc.1› ab_c ab c1 c1:hand a-b abc-1 _abc ab:abc ab-c1 é_ab éab"
    for mapping in ({"abc": "N1", "ab": "N2", "c1": "N3"}, {"abc": "N1", "a-b": "N2", "ab": "N3"}):
        out = ops.rewrite({"k": [text, ("abc",)], "abc": {"ab"}}, mapping)
        assert out["k"][0] == reference(text, mapping)
        assert out["k"][1] == (mapping["abc"],) and out[mapping["abc"]] == {mapping["ab"]}
    assert reference(text, {"abc": "N1", "ab": "N2", "c1": "N3"}).startswith("N1 abcd xabc N1.2 ‹granter#N1.1› ab_c N2 N3 N3:hand")
