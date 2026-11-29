"""Wave 110M follow-up: an instant put onto the battlefield with the table tools (a mis-drag; by the rules it can't be there, 304.4) is ignored by the "whenever a spell or
ability is put onto the stack" scan (Grip of Chaos), real Oracle text. Fierce Guardianship's "If you control a commander, you may cast this spell without paying its mana cost" is a
static permission (its condition the word "commander"), never a triggered ability: the scan reads triggered abilities only, so a later targeted spell still resolves.
Every scenario checks the replay and a save and a load.
"""

# ruff: noqa: F403, F405
from __future__ import annotations

import pytest

from tests.test_rules_wave110m_targeting import GRIP, aim
from tests.wave110m_kit import *

FREE = "If you control a commander, you may cast this spell without paying its mana cost.\n"
CYCLE = [  # (name, mana cost, color, second line): the free-with-a-commander instants (Commander 2020)
    ("Fierce Guardianship", "{2}{U}", "U", "Counter target noncreature spell."),
    ("Deflecting Swat", "{2}{R}", "R", "You may choose new targets for target spell or ability."),
    ("Deadly Rollick", "{3}{B}", "B", "Exile target creature."),
    ("Obscuring Haze", "{2}{G}", "G", "Prevent all damage that would be dealt this turn by creatures your opponents control."),
    ("Flawless Maneuver", "{2}{W}", "W", "Creatures you control gain indestructible until end of turn."),
]
INSTANTS = [card(name, set_code="w110x", number=f"X{i}", mana_cost=cost, cmc=3.0 + (name == "Deadly Rollick"), type_line="Instant", colors=[c], color_identity=[c],
                 oracle_text=FREE + line) for i, (name, cost, c, line) in enumerate(CYCLE)]


@pytest.fixture()
def cards(settings):
    settings.ensure_dirs()
    build_database([*fixture_cards(), *EXTRA, *INSTANTS], settings.cards_db_path, meta={"bulk_type": "test"})
    repo = CardRepository(settings.cards_db_path, ImageStore(settings.images_dir))
    yield repo
    repo.close()


@pytest.mark.parametrize("name", [c[0] for c in CYCLE])
def test_a_misplaced_instant_on_the_battlefield_does_not_stop_a_targeted_spell(cards, name):
    s = build(cards, [name, "Lightning Bolt"], [], forests=20)
    put(s, name)  # (the table's move tool: a mis-drag, allowed)
    assert zone_of(s, name) == "p1:battlefield"
    cast(s, "Lightning Bolt", ["p2"])
    answer(s)
    assert life(s, "p2") == 37
    next_turn(s)  # (a draw, an upkeep and the other turn's steps pass it by too)
    check(s)


def test_grip_of_chaos_still_triggers_beside_a_misplaced_instant(cards, monkeypatch):
    s = build(cards, ["Fierce Guardianship", GRIP, "Lightning Bolt"], ["Elite Vanguard"], forests=20)
    put(s, "Fierce Guardianship")
    put(s, GRIP)
    vanguard = put(s, "Elite Vanguard", "p2")
    aim(monkeypatch, vanguard.id)
    cast(s, "Lightning Bolt", ["p2"])
    answer(s)
    assert zone_of(s, "Elite Vanguard", "p2") == "p2:graveyard" and life(s, "p2") == 40  # (Grip moved the Bolt to the Vanguard)
    check(s)
