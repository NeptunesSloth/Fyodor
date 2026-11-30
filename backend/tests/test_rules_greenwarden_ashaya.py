"""-- gaps H (deck-playtest-3, long game 5) -- Ancient Greenwarden cast with Ashaya, Soul of the Wild and Traveling Chocobo on the battlefield:
each landfall ability triggered three times (318 triggers with 96 Scute Swarms). Checked against CR 2026-09-25: the engine is right.

* Ashaya: "Nontoken creatures you control are Forest lands in addition to their other types." 611.3c: continuous effects that modify a
  permanent's characteristics apply as it enters, "before determining whether the permanent will cause an ability to trigger when it enters";
  305.7 / 205.3i: it keeps its creature type and is a Forest land too. So Greenwarden entering is a land entering (603.6a: landfall triggers).
* 603.10: the continuous effects that exist immediately after the event are the ones used: Greenwarden's own "If a land entering causes a
  triggered ability of a permanent you control to trigger, that ability triggers an additional time" counts for its own entering (the same
  reading as Panharmonicon's ruling for an artifact entering together with it, trigger_multipliers.py). One additional time.
* Traveling Chocobo: "If a land or Bird you control entering the battlefield causes a triggered ability of a permanent you control to
  trigger, that ability triggers an additional time." Greenwarden is a land you control entering: one more. 603.2d: each such effect adds
  one. 1 + 1 + 1 = 3.
* Without Ashaya, Greenwarden is not a land: no landfall.
Real Oracle text; replay and a save/load round trip.
"""

from __future__ import annotations

import pytest

from tests.fixtures.cards import card, fixture_cards
from tests.game_helpers import act
from tests.test_rules_conditionals import build, settle, to_hand
from tests.test_rules_effects import mana, replay_matches
from tests.test_rules_wave5d_triggers import confirm_triggers, put, saved, triggered

EXTRA = [
    card("Ancient Greenwarden", set_code="tst", number="AG1", mana_cost="{4}{G}{G}", cmc=6.0, type_line="Creature — Elemental",
         oracle_text="Reach (This creature can block creatures with flying.)\nYou may play lands from your graveyard.\nIf a land entering causes a "
                     "triggered ability of a permanent you control to trigger, that ability triggers an additional time.",
         power="5", toughness="7", colors=["G"], color_identity=["G"], keywords=["Reach"]),
    card("Ashaya, Soul of the Wild", set_code="tst", number="AG2", mana_cost="{3}{G}{G}", cmc=5.0, type_line="Legendary Creature — Elemental",
         oracle_text="Ashaya's power and toughness are each equal to the number of lands you control.\nNontoken creatures you control are Forest "
                     "lands in addition to their other types. (They're still affected by summoning sickness.)",
         power="*", toughness="*", colors=["G"], color_identity=["G"]),
    card("Zendikar's Roil", set_code="tst", number="AG3", mana_cost="{3}{G}{G}", cmc=5.0, type_line="Enchantment",
         oracle_text="Landfall — Whenever a land you control enters, create a 2/2 green Elemental creature token.", colors=["G"], color_identity=["G"],
         keywords=["Landfall"]),
    card("Traveling Chocobo", set_code="tst", number="AG4", mana_cost="{2}{G}", cmc=3.0, type_line="Creature — Bird",
         oracle_text="You may look at the top card of your library any time.\nYou may play lands and cast Bird spells from the top of your library.\n"
                     "If a land or Bird you control entering the battlefield causes a triggered ability of a permanent you control to trigger, "
                     "that ability triggers an additional time.", power="3", toughness="2", colors=["G"], color_identity=["G"]),
]


@pytest.fixture()
def card_db(settings):
    from app.cards.importer import build_database

    settings.ensure_dirs()
    build_database([*fixture_cards(), *EXTRA], settings.cards_db_path, meta={"bulk_type": "test"})
    return settings.cards_db_path


def _roil_tokens(s):
    return sum(1 for c in s.state.cards.values() if c.name == "Elemental" and c.zone == "p1:battlefield")


def _cast_greenwarden(s):
    confirm_triggers(s)
    warden = to_hand(s, "Ancient Greenwarden")
    mana(s, G=2, C=4)
    act(s, "p1", type="cast_spell", card_id=warden.id)


@pytest.mark.parametrize(("chocobo", "expected"), [(False, 2), (True, 3)])
def test_greenwarden_entering_under_ashaya_is_a_land_entering(cards, chocobo, expected):
    s = build(cards, "Ancient Greenwarden", "Ashaya, Soul of the Wild", "Zendikar's Roil", "Traveling Chocobo")
    put(s, "Ashaya, Soul of the Wild")
    put(s, "Zendikar's Roil")
    if chocobo:
        put(s, "Traveling Chocobo")
    s = saved(s)
    _cast_greenwarden(s)
    assert triggered(s) == ["Zendikar's Roil"] * expected
    settle(s)
    assert _roil_tokens(s) == expected
    replay_matches(s)
    replay_matches(saved(s))


def test_without_ashaya_greenwarden_is_no_land(cards):
    s = build(cards, "Ancient Greenwarden", "Zendikar's Roil", "Traveling Chocobo")
    put(s, "Zendikar's Roil")
    put(s, "Traveling Chocobo")
    _cast_greenwarden(s)
    for _ in range(6):  # (the spell resolves: no "Triggered:" confirmation follows)
        d = s.state.rules.decision
        assert d is None or not d.prompt.startswith("Triggered: ")
        if d is not None or not s.state.zones.get("stack"):
            break
        act(s, s.state.rules.priority, type="pass_priority")
    assert any(c.name == "Ancient Greenwarden" and c.zone == "p1:battlefield" for c in s.state.cards.values())
    assert _roil_tokens(s) == 0
    replay_matches(s)
