"""-- gaps F -- a line that only begins with a keyword's word is not that keyword (app/rules/oracle.py ``_FORMS``): a card's name in its own
sentence ("Storm Seeker deals damage …", "Storm of Steel deals 2 damage …": 702.40a storm has no parameter), a flavor word ("Fear Gas —
Wraith can't be blocked.", 207.2d: not 702.36a fear), and another keyword ("Trample over planeswalkers", 702.19c: not plain trample). The
scan of every Commander-legal card in the card database for lines read as a keyword only by their first word found these four; the
others (Affinity for …, Equip Hero {1}, Gift a Food, Splice onto Arcane …, Bloodthirst X, …) are those keywords.

Real Oracle text; each scenario checks replay and a save/load round trip.
"""

from __future__ import annotations

import pytest

from app.cards.importer import build_database
from app.game.errors import ActionError
from app.game.factory import PlayerSetup, new_game
from app.game.session import GameSession
from app.rules import coverage
from app.rules.oracle import parse_abilities
from tests.fixtures.cards import card, fixture_cards
from tests.game_helpers import act, deck, enable, turn_on
from tests.wave9c_kit import check, mana

STORM_SEEKER = card("Storm Seeker", set_code="tst", number="KW1", mana_cost="{3}{G}", cmc=4.0, type_line="Instant",
                    oracle_text="Storm Seeker deals damage to target player equal to the number of cards in that player's hand.",
                    colors=["G"], color_identity=["G"], keywords=[])
STORM_OF_STEEL = card("Storm of Steel", set_code="tst", number="KW2", mana_cost="{3}{R}", cmc=4.0, type_line="Sorcery",
                      oracle_text="Storm of Steel deals 2 damage to each of one or two targets.", colors=["R"], color_identity=["R"], keywords=[])
WRAITH = card("Wraith, Vicious Vigilante", set_code="tst", number="KW3", mana_cost="{1}{W}{U}", cmc=3.0,
              type_line="Legendary Creature — Human Detective Hero", oracle_text="Double strike\nFear Gas — Wraith can't be blocked.",
              power="1", toughness="1", colors=["U", "W"], color_identity=["U", "W"], keywords=["Fear Gas", "Double strike"])
THRASTA = card("Thrasta, Tempest's Roar", set_code="tst", number="KW4", mana_cost="{10}{G}{G}", cmc=12.0,
               type_line="Legendary Creature — Dinosaur",
               oracle_text="This spell costs {3} less to cast for each other spell cast this turn.\nTrample, haste\nTrample over planeswalkers "
                           "(This creature can deal excess combat damage to the controller of the planeswalker it's attacking.)\nThrasta has "
                           "hexproof as long as it entered this turn.", power="7", toughness="7", colors=["G"], color_identity=["G"],
               keywords=["Haste", "Trample"])
THOPTER = card("Ornithopter", set_code="tst", number="KW5", mana_cost="{0}", cmc=0.0, type_line="Artifact Creature — Thopter",
               oracle_text="Flying", power="0", toughness="2", colors=[], color_identity=[], keywords=["Flying"])


@pytest.fixture()
def card_db(settings):
    settings.ensure_dirs()
    build_database([*fixture_cards(), STORM_SEEKER, STORM_OF_STEEL, WRAITH, THRASTA, THOPTER], settings.cards_db_path,
                   meta={"bulk_type": "test"})
    return settings.cards_db_path


def _abilities(c):
    return parse_abilities(c["oracle_text"], spell="Instant" in c["type_line"] or "Sorcery" in c["type_line"])


@pytest.mark.parametrize("c", [STORM_SEEKER, STORM_OF_STEEL])
def test_a_spell_named_after_a_keyword_is_its_sentence(cards, c):
    (line,) = _abilities(c)
    assert line.kind == "spell" and line.keywords == ()
    assert coverage.of_card_data(cards.resolve(c["name"])).level == "FULL"


def test_a_flavor_word_that_begins_with_a_keyword_is_not_the_keyword(cards):
    lines = _abilities(WRAITH)
    assert [(a.kind, a.keywords) for a in lines] == [("keywords", ("double strike",)), ("static", ())]
    assert coverage.of_card_data(cards.resolve(WRAITH["name"])).level == "FULL"


def test_trample_over_planeswalkers_is_not_plain_trample(cards):
    lines = _abilities(THRASTA)
    assert [a.keywords for a in lines if a.kind == "keywords"] == [("trample", "haste")]
    assert any(a.text == "Trample over planeswalkers" and a.kind != "keywords" for a in lines)
    cov = coverage.of_card_data(cards.resolve(THRASTA["name"]))
    assert cov.level == "PARTIAL" and any(f.label == "Trample over planeswalkers" and not f.supported for f in cov.features)


def _table(cards, mine, theirs=()):
    alice = deck(cards, "Krenko, Mob Boss", [*((1, n) for n in mine), (10, "Mountain"), (10, "Forest")])
    bob = deck(cards, "Atraxa, Praetors' Voice", [*((1, n) for n in theirs), (10, "Island")])
    s = GameSession(enable(new_game([PlayerSetup("Alice", cards=alice), PlayerSetup("Bob", cards=bob)], shuffle=False)), cards=cards)
    act(s, "p1", type="pass_priority")  # → Alice's main phase
    return s


def _named(s, name, pid="p1"):
    return next(c for c in s.state.cards.values() if c.name == name and c.owner == pid)


def _resolve(s):
    for _ in range(20):
        d = s.state.rules.decision
        assert d is None or d.kind != "manual_resolution", d.prompt
        if not s.state.zones.get("stack"):
            return
        act(s, s.state.rules.priority, type="pass_priority")
    raise AssertionError("never resolved")


def test_storm_seeker_deals_damage_equal_to_that_players_hand(cards):
    s = _table(cards, ["Storm Seeker"])
    islands = [c for c in s.state.zones["p2:library"] if s.state.cards[c].name == "Island"][:3]
    act(s, "p2", type="move", card_ids=islands, to={"zone": "hand", "player": "p2"})
    seeker = _named(s, "Storm Seeker")
    act(s, "p1", type="move", card_ids=[seeker.id], to={"zone": "hand", "player": "p1"})
    mana(s, G=1, C=3)
    life = s.state.players["p2"].life
    act(s, "p1", type="cast_spell", card_id=seeker.id, targets=["p2"])
    _resolve(s)
    assert s.state.players["p2"].life == life - 3 and s.state.cards[seeker.id].zone == "p1:graveyard"
    check(s)


def test_storm_of_steel_deals_2_damage_to_each_of_two_targets(cards):
    s = _table(cards, ["Storm of Steel"], ["Grizzly Bears"])
    bears = _named(s, "Grizzly Bears", "p2")
    act(s, "p2", type="move", card_ids=[bears.id], to={"zone": "battlefield", "player": "p2"})
    storm = _named(s, "Storm of Steel")
    act(s, "p1", type="move", card_ids=[storm.id], to={"zone": "hand", "player": "p1"})
    mana(s, R=1, C=3)
    life = s.state.players["p2"].life
    act(s, "p1", type="cast_spell", card_id=storm.id, targets=["p2", bears.id])
    _resolve(s)
    assert s.state.players["p2"].life == life - 2 and s.state.cards[bears.id].zone == "p2:graveyard"
    check(s)


def test_wraith_cant_be_blocked_even_by_an_artifact_creature(cards):
    """(read as fear, an artifact creature could block it: 702.36b)"""
    alice = deck(cards, "Krenko, Mob Boss", [(1, "Wraith, Vicious Vigilante"), (10, "Forest")])
    bob = deck(cards, "Atraxa, Praetors' Voice", [(1, "Ornithopter"), (10, "Island")])
    s = GameSession(new_game([PlayerSetup("Alice", cards=alice), PlayerSetup("Bob", cards=bob)], shuffle=False), cards=cards)
    wraith, thopter = _named(s, "Wraith, Vicious Vigilante"), _named(s, "Ornithopter", "p2")
    act(s, "p1", type="move", card_ids=[wraith.id], to={"zone": "battlefield", "player": "p1"})
    act(s, "p2", type="move", card_ids=[thopter.id], to={"zone": "battlefield", "player": "p2"})
    turn_on(s)  # (creatures already there aren't summoning sick)
    act(s, "p1", type="pass_priority")  # → Alice's main 1
    act(s, "p1", type="pass_priority")  # → combat: Alice declares attackers
    act(s, "p1", type="declare_attackers", attackers=[{"card_id": wraith.id, "target": "p2"}])
    d = s.state.rules.decision
    assert d is not None and d.kind == "declare_blockers" and d.player == "p2"
    with pytest.raises(ActionError):
        act(s, "p2", type="declare_blockers", blocks=[{"blocker_id": thopter.id, "attacker_id": wraith.id}])
    life = s.state.players["p2"].life
    act(s, "p2", type="declare_blockers", blocks=[])
    for _ in range(10):
        if s.state.turn.phase != "combat_damage" and s.state.players["p2"].life < life:
            break
        if s.state.rules.decision is None and s.state.rules.priority is not None:
            act(s, s.state.rules.priority, type="pass_priority")
    assert s.state.players["p2"].life == life - 2  # (double strike: 1 + 1)
    check(s)
