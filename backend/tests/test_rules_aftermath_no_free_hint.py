"""Aftermath (702.127a) is a permission to cast the half from a graveyard by paying its cost, never a free cast (118.9):
the player's view must not hint "free_castable" for it, while it stays castable for its aftermath cost."""

from __future__ import annotations

import pytest

from app.rules import view
from tests.fixtures.cards import card, fixture_cards
from tests.game_helpers import act
from tests.test_rules_effects import mana
from tests.test_rules_wave9b_exile_permission import build, find, put

EXTRA = [
    card("Dusk // Dawn", set_code="tst", number="ZA1", layout="split", mana_cost="{2}{W}{W} // {3}{W}{W}", cmc=9.0,
         type_line="Sorcery // Sorcery — Aftermath", colors=["W"], color_identity=["W"], image_uris=None,
         card_faces=[
             {"object": "card_face", "name": "Dusk", "mana_cost": "{2}{W}{W}", "type_line": "Sorcery", "colors": ["W"],
              "oracle_text": "Destroy all creatures with power 3 or greater."},
             {"object": "card_face", "name": "Dawn", "mana_cost": "{3}{W}{W}", "type_line": "Sorcery — Aftermath", "colors": ["W"],
              "oracle_text": "Aftermath (Cast this spell only from your graveyard. Then exile it.)\n"
                             "Return target creature card from your graveyard to your hand."}]),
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
