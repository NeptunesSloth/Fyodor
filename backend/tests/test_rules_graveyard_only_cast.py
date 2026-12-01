"""Only a real "cast this card only from your graveyard" restriction keeps a card from being cast from the hand (601.3, 101.2), real Oracle text.

* Haakon, Stromgald Scourge: "You may cast this card from your graveyard, but not from anywhere else." (2006-07-15 ruling): still refused from the hand.
* Forsaken Monument, Ultima, Origin of Oblivion ("Whenever you tap a permanent / a land for {C}, add an additional {C}") and Snowfall ("Spend this mana only to
  pay cumulative upkeep costs"): their mana trigger's definition carries an ``only`` (the mana it watches for, or the spend restriction), which is no cast
  restriction: they are cast from the hand like any card (casting.cast_grant and cast_limits read only the graveyard permission).
"""

from __future__ import annotations

import pytest

from app.game.errors import ActionError
from tests.fixtures.cards import card, fixture_cards
from tests.game_helpers import act
from tests.test_rules_conditionals import settle
from tests.wave9c_kit import build, card_named, check, mana, to_hand

EXTRA = [
    card("Forsaken Monument", set_code="tgo", number="O1", mana_cost="{5}", cmc=5.0, type_line="Legendary Artifact", colors=[], color_identity=[],
         oracle_text="Colorless creatures you control get +2/+2.\nWhenever you tap a permanent for {C}, add an additional {C}.\n"
                     "Whenever you cast a colorless spell, you gain 2 life."),
    card("Ultima, Origin of Oblivion", set_code="tgo", number="O2", mana_cost="{5}", cmc=5.0, type_line="Legendary Creature — God", colors=[],
         color_identity=[], keywords=["Flying"], power="4", toughness="4",
         oracle_text="Flying\nWhenever Ultima attacks, put a blight counter on target land. For as long as that land has a blight counter on it, it loses all "
                     "land types and abilities and has \"{T}: Add {C}.\"\nWhenever you tap a land for {C}, add an additional {C}."),
    card("Snowfall", set_code="tgo", number="O3", mana_cost="{2}{U}", cmc=3.0, type_line="Enchantment", colors=["U"], color_identity=["U"],
         keywords=["Cumulative upkeep"],
         oracle_text="Cumulative upkeep {U} (At the beginning of your upkeep, put an age counter on this permanent, then sacrifice it unless you pay its "
                     "upkeep cost for each age counter on it.)\nWhenever an Island is tapped for mana, its controller may add an additional {U}. If that "
                     "Island is snow, its controller may add an additional {U}{U} instead. Spend this mana only to pay cumulative upkeep costs."),
    card("Haakon, Stromgald Scourge", set_code="tgo", number="O4", mana_cost="{1}{B}{B}", cmc=3.0, type_line="Legendary Creature — Zombie Knight",
         colors=["B"], color_identity=["B"], power="3", toughness="3",
         oracle_text="You may cast this card from your graveyard, but not from anywhere else.\nAs long as Haakon is on the battlefield, you may cast Knight "
                     "spells from your graveyard.\nWhen Haakon dies, you lose 2 life."),
]


@pytest.fixture()
def card_db(settings):
    from app.cards.importer import build_database

    settings.ensure_dirs()
    known = {c["name"] for c in EXTRA}
    build_database([*(c for c in fixture_cards() if c["name"] not in known), *EXTRA], settings.cards_db_path, meta={"bulk_type": "test"})
    return settings.cards_db_path


@pytest.mark.parametrize("name, where, pay", [
    ("Forsaken Monument", "p1:battlefield", {"C": 5}),
    ("Ultima, Origin of Oblivion", "p1:battlefield", {"C": 5}),
    ("Snowfall", "p1:battlefield", {"C": 2, "U": 1}),
])
def test_a_mana_trigger_with_an_only_is_no_graveyard_restriction(cards, name, where, pay):
    from app.rules import view

    s = build(cards, [name], [])
    c = to_hand(s, name)
    mana(s, "p1", **pay)
    assert c.id in view.hints(s.state, "p1", cards)["castable"]
    act(s, "p1", type="cast_spell", card_id=c.id)
    settle(s)
    assert s.state.cards[c.id].zone == where
    check(s)


def test_haakon_still_cant_be_cast_from_the_hand(cards):
    from app.rules import view

    s = build(cards, ["Haakon, Stromgald Scourge"], [])
    haakon = to_hand(s, "Haakon, Stromgald Scourge")
    mana(s, "p1", B=2, G=1)
    assert haakon.id not in view.hints(s.state, "p1", cards)["castable"]
    with pytest.raises(ActionError):
        act(s, "p1", type="cast_spell", card_id=haakon.id)
    act(s, "p1", type="move", card_ids=[haakon.id], to={"player": "p1", "zone": "graveyard"})
    act(s, "p1", type="cast_spell", card_id=card_named(s, "Haakon, Stromgald Scourge").id)  # (from the graveyard he is cast)
    settle(s)
    assert s.state.cards[haakon.id].zone == "p1:battlefield"
    check(s)
