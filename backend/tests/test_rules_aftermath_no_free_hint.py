"""Aftermath (702.127a) is a permission to cast the half from a graveyard by paying its cost, never a free cast (118.9):
the player's view must not hint "free_castable" for it, while it stays castable for its aftermath cost. Dusk // Dawn; Grind // Dust and Never // Return (their Oracle
text and card data as the card database has them: an "Aftermath" keyword, each half a plain Sorcery) after their first half was cast from the hand and resolved."""

from __future__ import annotations

import pytest

from app.rules import view
from tests.fixtures.cards import card, fixture_cards
from tests.game_helpers import act
from tests.test_rules_effects import mana
from tests.test_rules_wave9b_exile_permission import answer, build, find, put
from tests.wave9c_kit import check

EXTRA = [
    card("Dusk // Dawn", set_code="tst", number="ZA1", layout="split", mana_cost="{2}{W}{W} // {3}{W}{W}", cmc=9.0,
         type_line="Sorcery // Sorcery — Aftermath", colors=["W"], color_identity=["W"], image_uris=None,
         card_faces=[
             {"object": "card_face", "name": "Dusk", "mana_cost": "{2}{W}{W}", "type_line": "Sorcery", "colors": ["W"],
              "oracle_text": "Destroy all creatures with power 3 or greater."},
             {"object": "card_face", "name": "Dawn", "mana_cost": "{3}{W}{W}", "type_line": "Sorcery — Aftermath", "colors": ["W"],
              "oracle_text": "Aftermath (Cast this spell only from your graveyard. Then exile it.)\n"
                             "Return target creature card from your graveyard to your hand."}]),
    card("Grind // Dust", set_code="tst", number="ZA3", layout="split", mana_cost="{1}{B} // {3}{W}", cmc=6.0, type_line="Sorcery // Sorcery",
         colors=["B", "W"], color_identity=["B", "W"], keywords=["Aftermath"], image_uris=None,
         card_faces=[
             {"object": "card_face", "name": "Grind", "mana_cost": "{1}{B}", "type_line": "Sorcery",
              "oracle_text": "Put a -1/-1 counter on each of up to two target creatures."},
             {"object": "card_face", "name": "Dust", "mana_cost": "{3}{W}", "type_line": "Sorcery",
              "oracle_text": "Aftermath (Cast this spell only from your graveyard. Then exile it.)\n"
                             "Exile any number of target creatures that have -1/-1 counters on them."}]),
    card("Never // Return", set_code="tst", number="ZA4", layout="split", mana_cost="{1}{B}{B} // {3}{B}", cmc=7.0, type_line="Sorcery // Sorcery",
         colors=["B"], color_identity=["B"], keywords=["Aftermath"], image_uris=None,
         card_faces=[
             {"object": "card_face", "name": "Never", "mana_cost": "{1}{B}{B}", "type_line": "Sorcery",
              "oracle_text": "Destroy target creature or planeswalker."},
             {"object": "card_face", "name": "Return", "mana_cost": "{3}{B}", "type_line": "Sorcery",
              "oracle_text": "Aftermath (Cast this spell only from your graveyard. Then exile it.)\n"
                             "Exile target card from a graveyard. Create a 2/2 black Zombie creature token."}]),
    # (Dracogenesis's wording, "You may cast Dragon spells without paying their mana costs.", for sorceries: a free permission with no zone of
    # its own, which covers the zones a card can be cast from anyway, aftermath's graveyard included)
    card("Aftermath Test Freedom", set_code="tst", number="ZA5", mana_cost="{6}{R}{R}", cmc=8.0, type_line="Enchantment", colors=["R"],
         color_identity=["R"], oracle_text="You may cast sorcery spells without paying their mana costs."),
    card("Aftermath Test Elf", set_code="tst", number="ZA2", mana_cost="{G}", cmc=1.0, type_line="Creature — Elf", power="2",
         toughness="2", colors=["G"], color_identity=["G"], oracle_text=""),
]


@pytest.fixture()
def card_db(settings):
    from app.cards.importer import build_database

    settings.ensure_dirs()
    build_database([*fixture_cards(), *EXTRA], settings.cards_db_path, meta={"bulk_type": "test"})
    return settings.cards_db_path


def test_aftermath_in_graveyard_is_castable_but_not_hinted_free(cards):
    s = build(cards, p1=("Dusk // Dawn", "Aftermath Test Elf"))
    elf = put(s, "Aftermath Test Elf", "graveyard")  # (Dawn needs a creature card in the graveyard as its target)
    c = put(s, "Dusk // Dawn", "graveyard")
    mana(s, C=3, W=2)
    hints = view.hints(s.state, "p1", cards)
    assert c.id in hints["castable"]
    assert c.id not in hints["free_castable"]  # 118.9: aftermath is paid for, never free
    act(s, "p1", type="cast_spell", card_id=c.id, face=1, targets=[elf.id])  # still castable for its aftermath cost
    assert find(s, "Dusk // Dawn").zone != "p1:graveyard"  # cast (aftermath then exiles it, 702.127a)
    answer(s)
    assert find(s, "Dusk // Dawn").zone == "p1:exile" and find(s, "Aftermath Test Elf").zone == "p1:hand"  # (Dawn returned the Elf)
    check(s)


def test_aftermath_with_a_genuine_free_permission_is_still_offered_free(cards):
    """118.9: a permission that really lets a sorcery be cast without paying its mana cost makes Dawn free from the graveyard too
    (aftermath only says where it may be cast from, 702.127a)."""
    s = build(cards, p1=("Dusk // Dawn", "Aftermath Test Elf", "Aftermath Test Freedom"))
    put(s, "Aftermath Test Freedom", "battlefield")
    elf = put(s, "Aftermath Test Elf", "graveyard")
    c = put(s, "Dusk // Dawn", "graveyard")
    hints = view.hints(s.state, "p1", cards)
    assert c.id in hints["free_castable"] and elf.zone == "p1:graveyard"
    act(s, "p1", type="cast_spell", card_id=c.id, face=1, targets=[elf.id], free=True)  # (and the cast is free: no mana in the pool)
    assert s.state.players["p1"].mana == {}
    answer(s)
    assert find(s, "Dusk // Dawn").zone == "p1:exile" and find(s, "Aftermath Test Elf").zone == "p1:hand"
    check(s)


def _cast_front_then_check(s, cards, c, front_targets, back_targets):
    from tests.test_rules_wave9b_exile_permission import answer

    act(s, "p1", type="cast_spell", card_id=c.id, face=0, targets=front_targets)
    answer(s)
    assert find(s, c.name).zone == "p1:graveyard"  # (the first half resolved: the card is in the graveyard)
    hints = view.hints(s.state, "p1", cards)
    assert c.id in hints["castable"]
    assert c.id not in hints["free_castable"]  # 118.9: aftermath is paid for, never free
    act(s, "p1", type="cast_spell", card_id=c.id, face=1, targets=back_targets)  # castable for its aftermath cost
    answer(s)
    assert find(s, c.name).zone == "p1:exile"  # 702.127a: then exiled


def test_grind_dust_is_castable_from_the_graveyard_but_not_hinted_free(cards):
    from tests.wave9c_kit import check

    s = build(cards, p1=("Grind // Dust", "Aftermath Test Elf"))
    elf = put(s, "Aftermath Test Elf", "battlefield")
    c = put(s, "Grind // Dust", "hand")
    mana(s, B=1, C=1)
    mana(s, W=1, C=3)
    _cast_front_then_check(s, cards, c, [elf.id], [elf.id])
    assert find(s, "Aftermath Test Elf").zone == "p1:exile"  # (Dust exiled the Elf with its -1/-1 counter)
    check(s)


def test_never_return_is_castable_from_the_graveyard_but_not_hinted_free(cards):
    from tests.wave9c_kit import check

    s = build(cards, p1=("Never // Return", "Aftermath Test Elf"))
    elf = put(s, "Aftermath Test Elf", "battlefield")
    c = put(s, "Never // Return", "hand")
    mana(s, B=3, C=1)
    mana(s, B=1, C=3)
    _cast_front_then_check(s, cards, c, [elf.id], [elf.id])
    assert find(s, "Aftermath Test Elf").zone == "p1:exile"  # (Never destroyed it; Return exiled the card from the graveyard)
    check(s)
