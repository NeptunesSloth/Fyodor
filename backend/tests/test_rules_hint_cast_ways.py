"""-- gaps F (playtest 3 finding 7) -- what the hints say can be cast or activated is what the engine then accepts, and they say how:

* Phoenix Down's modal ability (602.2b → 700.2a) with no mode that can be chosen is not listed as activatable.
* Galadriel's Dismissal (kicker) and Into the Flood Maw (gift) with no creature to target: only the kicked cast (the gift promised) has its
  targets (601.2c). They are castable only when that cast is, with the kicker paid, and the hints list them as ``kicked_only``.
* An adventure (715.3) whose one half can be cast now names it in ``castable_faces``: Murderous Rider at instant speed (only Swift End),
  Twice Upon a Time without two Doctors (only Unlikely Meeting).

Real Oracle text; each cast scenario checks replay and a save/load round trip.
"""

from __future__ import annotations

import pytest

from app.cards.importer import build_database
from app.game.errors import ActionError
from tests.fixtures.cards import card, fixture_cards
from tests.game_helpers import act
from tests.wave9c_kit import build, card_named, check, mana

PHOENIX_DOWN = card("Phoenix Down", set_code="tst", number="HW1", mana_cost="{W}", cmc=1.0, type_line="Artifact",
                    oracle_text="{1}{W}, {T}, Exile this artifact: Choose one —\n• Return target creature card with mana value 4 or less from "
                                "your graveyard to the battlefield tapped.\n• Exile target Skeleton, Spirit, or Zombie.",
                    colors=["W"], color_identity=["W"], keywords=[])
DISMISSAL = card("Galadriel's Dismissal", set_code="tst", number="HW2", mana_cost="{W}", cmc=1.0, type_line="Instant",
                 oracle_text="Kicker {2}{W} (You may pay an additional {2}{W} as you cast this spell.)\nTarget creature phases out. If this "
                             "spell was kicked, each creature target player controls phases out instead. (Treat phased-out creatures and "
                             "anything attached to them as though they don't exist until their controller's next turn.)",
                 colors=["W"], color_identity=["W"], keywords=["Kicker"])
FLOOD_MAW = card("Into the Flood Maw", set_code="tst", number="HW3", mana_cost="{U}", cmc=1.0, type_line="Instant",
                 oracle_text="Gift a tapped Fish (You may promise an opponent a gift as you cast this spell. If you do, they create a tapped "
                             "1/1 blue Fish creature token before its other effects.)\nReturn target creature an opponent controls to its "
                             "owner's hand. If the gift was promised, instead return target nonland permanent an opponent controls to its "
                             "owner's hand.", colors=["U"], color_identity=["U"], keywords=["Gift"])
RIDER = card("Murderous Rider // Swift End", set_code="tst", number="HW4", layout="adventure", mana_cost="{1}{B}{B} // {1}{B}{B}", cmc=3.0,
             type_line="Creature — Zombie Knight // Instant — Adventure", colors=["B"], color_identity=["B"], keywords=["Lifelink"],
             card_faces=[
                 {"object": "card_face", "name": "Murderous Rider", "mana_cost": "{1}{B}{B}", "type_line": "Creature — Zombie Knight",
                  "oracle_text": "Lifelink\nWhen this creature dies, put it on the bottom of its owner's library.", "power": "2", "toughness": "3"},
                 {"object": "card_face", "name": "Swift End", "mana_cost": "{1}{B}{B}", "type_line": "Instant — Adventure",
                  "oracle_text": "Destroy target creature or planeswalker. You lose 2 life. (Then exile this card. You may cast the creature "
                                 "later from exile.)"},
             ])
TWICE = card("Twice Upon a Time // Unlikely Meeting", set_code="tst", number="HW5", layout="adventure", mana_cost="{4}{U}{U} // {2}{U}",
             cmc=6.0, type_line="Sorcery // Sorcery — Adventure", colors=["U"], color_identity=["U"], keywords=[],
             card_faces=[
                 {"object": "card_face", "name": "Twice Upon a Time", "mana_cost": "{4}{U}{U}", "type_line": "Sorcery",
                  "oracle_text": "Cast this spell only if you control two or more Doctors.\nTake an extra turn after this one. Exile Twice Upon a Time."},
                 {"object": "card_face", "name": "Unlikely Meeting", "mana_cost": "{2}{U}", "type_line": "Sorcery — Adventure",
                  "oracle_text": "Search your library for a Doctor card, reveal it, put it into your hand, then shuffle."},
             ])


@pytest.fixture()
def card_db(settings):
    settings.ensure_dirs()
    build_database([*fixture_cards(), PHOENIX_DOWN, DISMISSAL, FLOOD_MAW, RIDER, TWICE], settings.cards_db_path, meta={"bulk_type": "test"})
    return settings.cards_db_path


def hints(s, pid="p1"):
    return s.view(pid)["rules"]["hints"]


def _put(s, name, pid="p1", zone="battlefield"):
    c = card_named(s, name, pid)
    act(s, pid, type="move", card_ids=[c.id], to={"zone": zone, "player": pid})
    return c


# -- Phoenix Down -----------------------------------------------------------------------------------------------------------------------
def test_a_modal_ability_with_no_mode_that_can_be_chosen_is_not_activatable(cards):
    s = build(cards, ["Phoenix Down"], ["Murderous Rider // Swift End"])
    down = _put(s, "Phoenix Down")
    mana(s, W=2)
    assert not [x for x in hints(s).get("activatable", []) if x["card_id"] == down.id]
    with pytest.raises(ActionError, match="no mode"):
        act(s, "p1", type="activate_ability", card_id=down.id, ability=0)
    _put(s, "Murderous Rider // Swift End", "p2")  # (a Zombie: "Exile target Skeleton, Spirit, or Zombie" can be chosen)
    assert [x for x in hints(s).get("activatable", []) if x["card_id"] == down.id]
    act(s, "p1", type="activate_ability", card_id=down.id, ability=0)
    assert s.state.rules.decision is not None or s.state.zones.get("stack")
    check(s)


# -- kicker / gift: only the kicked cast has its targets -------------------------------------------------------------------------------
def test_only_the_kicked_cast_is_castable_and_the_hints_say_so(cards):
    s = build(cards, ["Galadriel's Dismissal"])
    g = _put(s, "Galadriel's Dismissal", zone="hand")
    mana(s, W=1)
    assert g.id not in hints(s).get("castable", [])  # (no creature: the plain cast has no target, and {W} doesn't pay the kicker)
    mana(s, W=3)
    h = hints(s)
    assert g.id in h["castable"] and g.id in h["kicked_only"]
    with pytest.raises(ActionError, match="no legal target"):
        act(s, "p1", type="cast_spell", card_id=g.id)
    act(s, "p1", type="cast_spell", card_id=g.id, kicker=1)
    for _ in range(8):
        d = s.state.rules.decision
        if d is not None:
            act(s, d.player, type="choose", decision_id=d.id, option_ids=["p2" if any(o.id == "p2" for o in d.options) else d.options[0].id])
        elif s.state.zones.get("stack"):
            act(s, s.state.rules.priority, type="pass_priority")
        else:
            break
    assert s.state.cards[g.id].zone == "p1:graveyard"
    check(s)


def test_a_creature_to_target_makes_the_plain_cast_castable_again(cards):
    s = build(cards, ["Galadriel's Dismissal"], ["Murderous Rider // Swift End"])
    g = _put(s, "Galadriel's Dismissal", zone="hand")
    _put(s, "Murderous Rider // Swift End", "p2")
    mana(s, W=1)
    h = hints(s)
    assert g.id in h["castable"] and g.id not in h.get("kicked_only", [])


def test_the_gift_only_cast_is_listed_kicked_only(cards):
    s = build(cards, ["Into the Flood Maw"], ["Sol Ring"])
    maw = _put(s, "Into the Flood Maw", zone="hand")
    _put(s, "Sol Ring", "p2")  # (a nonland permanent, no creature)
    mana(s, U=1)
    h = hints(s)
    assert maw.id in h["castable"] and maw.id in h["kicked_only"]
    with pytest.raises(ActionError, match="no legal target"):
        act(s, "p1", type="cast_spell", card_id=maw.id)


# -- adventures: which half -------------------------------------------------------------------------------------------------------------
def test_at_instant_speed_only_the_adventure_half_is_listed(cards):
    s = build(cards, ["Murderous Rider // Swift End", "Lightning Bolt"], ["Murderous Rider // Swift End"])
    rider = _put(s, "Murderous Rider // Swift End", zone="hand")
    theirs = _put(s, "Murderous Rider // Swift End", "p2")
    assert hints(s).get("castable_faces", {}).get(rider.id) is None  # (no mana: not castable at all)
    mana(s, B=2, C=1, R=1)
    assert hints(s)["castable_faces"][rider.id] == [0, 1]  # (main phase, empty stack: either)
    bolt = _put(s, "Lightning Bolt", zone="hand")
    act(s, "p1", type="set_prefs", hold_priority=True)  # (Alice keeps priority after casting: 117.3c)
    act(s, "p1", type="cast_spell", card_id=bolt.id, targets=["p2"])
    assert s.state.zones.get("stack") and s.state.rules.priority == "p1"
    assert hints(s)["castable_faces"][rider.id] == [1]  # (a spell on the stack: only Swift End, an instant)
    with pytest.raises(ActionError):
        act(s, "p1", type="cast_spell", card_id=rider.id, face=0)
    act(s, "p1", type="cast_spell", card_id=rider.id, face=1, targets=[theirs.id])
    for _ in range(8):
        if not s.state.zones.get("stack"):
            break
        act(s, s.state.rules.priority, type="pass_priority")
    assert s.state.cards[theirs.id].zone != "p2:battlefield" and s.state.cards[rider.id].zone == "p1:exile"
    check(s)


def test_a_half_that_cant_be_cast_is_not_listed(cards):
    s = build(cards, ["Twice Upon a Time // Unlikely Meeting"])
    twice = _put(s, "Twice Upon a Time // Unlikely Meeting", zone="hand")
    mana(s, U=2, C=4)
    assert hints(s)["castable_faces"][twice.id] == [1]  # (no Doctors: only Unlikely Meeting)


# -- gaps G1 -- the test opponent casts the one way the hints say: kicked (the gift promised), or the half that can be cast -----------------
def _bot_casts(s, card_id):
    """The test opponent's first play of ``card_id``, sent as it would send it (accepted, or the ActionError raised)."""
    from app.game import bot

    plays = [p for p in bot.decide(bot.observe(s.state, "p1", s.cards), s.cards, {}) if p.get("card_id") == card_id]
    assert plays, "the test opponent didn't try it"
    act(s, "p1", **plays[0])
    return plays[0]


def _resolve(s):
    for _ in range(8):
        d = s.state.rules.decision
        if d is not None:
            pick = ["p2"] if any(o.id == "p2" for o in d.options) else [o.id for o in d.options][:max(1, d.min_choices)] if d.min_choices else []
            act(s, d.player, type="choose", decision_id=d.id, option_ids=pick)
        elif s.state.zones.get("stack"):
            act(s, s.state.rules.priority, type="pass_priority")
        else:
            return


def test_the_test_opponent_promises_the_gift_when_only_that_cast_has_its_targets(cards, monkeypatch):
    from app.game import bot

    monkeypatch.setattr(bot, "_worth_casting", lambda b, c: True)  # (a bounce worth casting at a mana rock: the point is how it is cast)
    s = build(cards, ["Into the Flood Maw"], ["Sol Ring"])
    maw = _put(s, "Into the Flood Maw", zone="hand")
    ring = _put(s, "Sol Ring", "p2")
    mana(s, U=1)
    sent = _bot_casts(s, maw.id)
    assert sent.get("optional_costs") == [f"{maw.id}:gift"] and not sent.get("kicker")  # (702.174a: the gift is announced, not a kicker)
    _resolve(s)
    assert s.state.cards[ring.id].zone == "p2:hand" and s.state.cards[maw.id].zone == "p1:graveyard"
    check(s)


def test_the_test_opponent_casts_the_half_that_can_be_cast(cards, monkeypatch):
    from app.game import bot

    monkeypatch.setattr(bot, "_worth_casting", lambda b, c: True)  # (the point is which half it casts)
    s = build(cards, ["Twice Upon a Time // Unlikely Meeting"])
    twice = _put(s, "Twice Upon a Time // Unlikely Meeting", zone="hand")
    mana(s, U=2, C=4)
    sent = _bot_casts(s, twice.id)
    assert sent.get("face") == 1
    _resolve(s)
    assert s.state.cards[twice.id].zone == "p1:exile"  # (an adventure resolved: exiled, the creature half castable later, 715.4)
    check(s)


def test_the_test_opponent_kicks_a_spell_only_whose_kicked_cast_has_its_targets(cards, monkeypatch):
    from app.game import bot

    monkeypatch.setattr(bot, "_worth_casting", lambda b, c: True)
    s = build(cards, ["Galadriel's Dismissal"])
    g = _put(s, "Galadriel's Dismissal", zone="hand")
    mana(s, W=4)
    sent = _bot_casts(s, g.id)
    assert sent.get("kicker") == 1 and not sent.get("optional_costs")
    _resolve(s)
    assert s.state.cards[g.id].zone == "p1:graveyard"
    check(s)
