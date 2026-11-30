"""-- gaps F (playtest 3 finding 9) -- REPEAT a sequence whose choice names an object made anew each time: Isochron Scepter's copy of the
imprinted Dramatic Reversal (707.12) is a new object every activation (400.7), so "cast the copy" offers a new option each iteration. The
repeat matches the recorded choice to the option that stands for it (made during this iteration, same name: engine._same_roles), and
still stops when there is no telling which one the player meant.

Real Oracle text: Dramatic Reversal + Isochron Scepter + Sol Ring and Arcane Signet (net one mana a loop), repeated ×20; replay and a
save/load round trip.
"""

from __future__ import annotations

import json

import pytest

from app.cards.importer import build_database
from app.game.rules_state import Decision, DecisionOption
from app.rules import engine
from app.rules.plan import Plan
from tests.fixtures.cards import card, fixture_cards
from tests.game_helpers import act
from tests.wave9c_kit import build, card_named, check, mana

SCEPTER = card("Isochron Scepter", set_code="tst", number="RP1", mana_cost="{2}", cmc=2.0, type_line="Artifact",
               oracle_text="Imprint — When this artifact enters, you may exile an instant card with mana value 2 or less from your hand.\n"
                           "{2}, {T}: You may copy the exiled card. If you do, you may cast the copy without paying its mana cost.",
               colors=[], color_identity=[], keywords=["Imprint"])
REVERSAL = card("Dramatic Reversal", set_code="tst", number="RP2", mana_cost="{1}{U}", cmc=2.0, type_line="Instant",
                oracle_text="Untap all nonland permanents you control.", colors=["U"], color_identity=["U"], keywords=[])


@pytest.fixture()
def card_db(settings):
    settings.ensure_dirs()
    build_database([*fixture_cards(), SCEPTER, REVERSAL], settings.cards_db_path, meta={"bulk_type": "test"})
    return settings.cards_db_path


def _answer(s, pick):
    """Every decision of Alice's until none is left: ``pick(d)`` the option ids."""
    for _ in range(20):
        d = s.state.rules.decision
        if d is None:
            if s.state.zones.get("stack"):
                act(s, s.state.rules.priority, type="pass_priority")
                continue
            return
        act(s, d.player, type="choose", decision_id=d.id, option_ids=pick(d))
    raise AssertionError("never settled")


def _pool(s):
    p = s.state.players["p1"]
    return sum(p.mana.values()) + len(p.mana_units)


def scepter_loop(cards):
    """Alice: Isochron Scepter with Dramatic Reversal imprinted, Sol Ring and Arcane Signet; the loop done once by hand."""
    s = build(cards, ["Isochron Scepter", "Dramatic Reversal", "Sol Ring", "Arcane Signet"])
    for name in ("Sol Ring", "Arcane Signet"):
        c = card_named(s, name)
        act(s, "p1", type="move", card_ids=[c.id], to={"zone": "battlefield", "player": "p1"})
    reversal, scepter = card_named(s, "Dramatic Reversal"), card_named(s, "Isochron Scepter")
    act(s, "p1", type="move", card_ids=[reversal.id, scepter.id], to={"zone": "hand", "player": "p1"})
    mana(s, C=2)
    act(s, "p1", type="cast_spell", card_id=scepter.id)
    _answer(s, lambda d: [o.id for o in d.options if o.id in ("yes", reversal.id)][:1] or [d.options[0].id])  # (imprint the Reversal)
    assert s.state.cards[reversal.id].zone == "p1:exile"
    sol, signet = card_named(s, "Sol Ring"), card_named(s, "Arcane Signet")
    act(s, "p1", type="activate_ability", card_id=sol.id, ability=0)
    act(s, "p1", type="activate_ability", card_id=signet.id, ability=0)
    _answer(s, lambda d: [d.options[0].id])  # (the Signet's colour, if asked)
    act(s, "p1", type="activate_ability", card_id=scepter.id, ability=1)
    d = s.state.rules.decision
    assert d is not None and [o.label for o in d.options] == ["Dramatic Reversal"]  # (the copy: a new object)
    _answer(s, lambda d: [d.options[0].id])  # (cast the copy; it resolves: everything untaps)
    assert not s.state.cards[sol.id].tapped and not s.state.cards[signet.id].tapped and not s.state.cards[scepter.id].tapped
    return s


def test_repeat_carries_the_choice_of_the_new_copy_through_twenty_loops(cards):
    s = scepter_loop(cards)
    recent = s.state.rules.recent["p1"]
    count = len(recent) - max(i for i, p in enumerate(recent) if p["type"] == "activate_ability" and
                              s.state.cards[p["card_id"]].name == "Sol Ring")
    assert count == 4  # (Sol Ring, Arcane Signet (one colour: Krenko's red), Isochron Scepter, cast the copy)
    pool = _pool(s)
    act(s, "p1", type="repeat_sequence", count=count, times=20)
    line = json.dumps(s.view("p1")["log"][-1], ensure_ascii=False)
    assert "repeated the sequence ×20" in line and "stopped" not in line
    assert _pool(s) == pool + 20  # (+2 +1 −2 a loop)
    assert s.state.cards[card_named(s, "Dramatic Reversal").id].zone == "p1:exile" and not s.state.zones.get("stack")
    check(s)


def test_a_choice_with_no_one_option_standing_for_it_still_stops_the_repeat(cards):
    s = build(cards)
    plan = Plan(s.state, "p1", cards, None)
    known = next(iter(s.state.cards))
    name = s.state.cards[known].name
    d = Decision(id="d", player="p1", kind="choose_cards", prompt="Choose", options=[DecisionOption(id=known, label=name, card_id=known)],
                 resume={"step": "x"})
    # (the recorded object is gone, and the only option of that name was on the table before this iteration: not one made by it)
    assert engine._same_roles(plan, d, ["gone"], set(s.state.cards), {"gone": name}) is None
    assert engine._same_roles(plan, d, ["gone"], set(s.state.cards) - {known}, {"gone": name}) == [known]
    two = d.model_copy(update={"options": [*d.options, DecisionOption(id="other", label=name, card_id=known)]})
    assert engine._same_roles(plan, two, ["gone"], set(s.state.cards) - {known}, {"gone": name}) is None  # (two: ambiguous)
    assert engine._same_roles(plan, d, ["gone"], set(), {}) is None  # (no name known for it)



# -- gaps G1 (review 4 M3) -- only an object the recorded run itself made is stood in for: a chosen object that was on the table before the
# run and is gone stops the repeat, never silently replaced by a new object of its name ------------------------------------------------
def test_the_copy_chosen_by_hand_is_recorded_as_made_in_the_run(cards):
    s = scepter_loop(cards)
    recent, born = s.state.rules.recent["p1"], s.state.rules.recent_born["p1"]
    assert len(born) == len(recent)
    copy_chosen = recent[-1]["option_ids"][0]
    assert recent[-1]["type"] == "choose" and copy_chosen in {cid for ids in born for cid in ids}
    assert copy_chosen not in born[-1]  # (made by the activation before it, not by the choice)
    check(s)


def test_a_gone_object_from_before_the_run_is_never_stood_in_for(cards):
    s = build(cards)
    plan = Plan(s.state, "p1", cards, None)
    old, new = [cid for cid, c in s.state.cards.items() if c.name == "Forest"][:2]
    d = Decision(id="d", player="p1", kind="choose_cards", prompt="Choose", options=[DecisionOption(id=new, label="Forest", card_id=new)],
                 resume={"step": "x"})
    before = set(s.state.cards) - {new}  # (``new`` stands for an object made during this iteration, the only one of that name offered)
    assert engine._same_roles(plan, d, [old], before, {}, {old}) == [new]  # (``old`` was itself made in the recorded run)
    assert engine._same_roles(plan, d, [old], before, {}, set()) is None  # (``old`` was on the table before the run: stop)
    assert engine._same_roles(plan, d, [old], before, {}) is None


def test_an_older_save_without_the_record_stops_the_repeat_as_before(cards):
    """A table saved before the record existed (no ``recent_born``): nothing chosen is known to be made in the run, so a recorded object
    that is gone stops the repeat ("it needed a different choice"), as it did before gaps F."""
    from app.game.errors import ActionError
    from app.game.history import History
    from app.game.session import GameSession

    s = scepter_loop(cards)
    saved = s.history.to_dict()

    def strip(x):
        if isinstance(x, dict):
            return {k: strip(v) for k, v in x.items() if k != "recent_born"}
        if isinstance(x, list):
            return [strip(v) for v in x]
        return x

    old = GameSession(History.from_dict(strip(saved)).rebuild(), cards=s.cards)
    assert not old.state.rules.recent_born
    count = 4
    with pytest.raises(ActionError, match="needed a different choice"):
        act(old, "p1", type="repeat_sequence", count=count, times=5)
    check(old)
