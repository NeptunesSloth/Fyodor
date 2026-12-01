"""-- gaps E -- an instant or sorcery whose only abilities are keywords the engine carries out resolves by itself (608.2: it has no
instruction of its own to follow), instead of asking for it to be resolved by hand.

Into the Time Vortex (real Oracle text: "Cascade (…)\nRebound (…)"): 702.85a cascade triggers as it is cast and casts Lightning Bolt;
702.88a rebound exiles it as it resolves; at the beginning of the next upkeep it is cast from exile without paying its mana cost, cascades
again (Shock), and resolves into the graveyard. No question at any point is "resolve it by hand". Replay and a save/load round trip.
"""

from __future__ import annotations

import pytest

from app.cards.importer import build_database
from app.rules import coverage, scripts
from app.rules.characteristics import printed_from_data
from tests.fixtures.cards import card, fixture_cards
from tests.game_helpers import act
from tests.wave9c_kit import build, card_named, check, mana, to_hand

VORTEX = card("Into the Time Vortex", set_code="tst", number="TV1", mana_cost="{4}{R}", cmc=5.0, type_line="Sorcery",
              oracle_text="Cascade (When you cast this spell, exile cards from the top of your library until you exile a nonland card that "
                          "costs less. You may cast it without paying its mana cost. Put the exiled cards on the bottom in a random order.)\n"
                          "Rebound (If you cast this spell from your hand, exile it as it resolves. At the beginning of your next upkeep, you "
                          "may cast this card from exile without paying its mana cost.)",
              colors=["R"], color_identity=["R"], keywords=["Rebound", "Cascade"])
SHOCK = card("Shock", set_code="tst", number="SH1", mana_cost="{R}", cmc=1.0, type_line="Instant",
             oracle_text="Shock deals 2 damage to any target.", colors=["R"], color_identity=["R"], keywords=[])


@pytest.fixture()
def card_db(settings):
    settings.ensure_dirs()
    known = {c["name"] for c in fixture_cards()}
    build_database([*fixture_cards(), VORTEX, *([SHOCK] if "Shock" not in known else [])], settings.cards_db_path, meta={"bulk_type": "test"})
    return settings.cards_db_path


def test_into_the_time_vortex_is_full_and_resolves_with_no_instruction(cards):
    data = cards.resolve("Into the Time Vortex")
    assert coverage.of_card_data(data).level == "FULL"
    assert scripts.spell_definition(printed_from_data(data)) is not None


def _run(s, seen, until, limit=200):
    for _ in range(limit):
        if until(s):
            return
        d = s.state.rules.decision
        if d is not None:
            seen.append((d.kind, d.prompt))
            assert d.kind != "manual_resolution", d.prompt
            ids = [o.id for o in d.options]
            if d.kind == "declare_attackers":
                act(s, d.player, type="declare_attackers")
            elif d.kind == "declare_blockers":
                act(s, d.player, type="declare_blockers")
            elif "yes" in ids:
                act(s, d.player, type="choose", decision_id=d.id, option_ids=["yes"])  # (cast it: cascade, rebound)
            elif "p2" in ids:
                act(s, d.player, type="choose", decision_id=d.id, option_ids=["p2"])  # (Bolt and Shock at Bob)
            else:
                act(s, d.player, type="choose", decision_id=d.id, option_ids=ids[: max(1, d.min_choices)])
        else:
            act(s, s.state.rules.priority, type="pass_priority")
    raise AssertionError(f"stuck: {seen[-3:]}")


def test_into_the_time_vortex_cascades_rebounds_and_cascades_again(cards):
    s = build(cards, ["Into the Time Vortex", "Lightning Bolt", "Shock"])
    vortex = to_hand(s, "Into the Time Vortex")
    bolt, shock = card_named(s, "Lightning Bolt"), card_named(s, "Shock")
    act(s, "p1", type="move", card_ids=[shock.id], to={"zone": "library", "player": "p1"}, position="top")
    act(s, "p1", type="move", card_ids=[bolt.id], to={"zone": "library", "player": "p1"}, position="top")
    assert s.state.zones["p1:library"][:2] == [bolt.id, shock.id]
    mana(s, R=1, C=4)
    act(s, "p1", type="cast_spell", card_id=vortex.id)
    seen: list[tuple[str, str]] = []
    _run(s, seen, lambda s: not s.state.zones.get("stack") and s.state.rules.decision is None)
    assert s.state.cards[vortex.id].zone == "p1:exile"  # (702.88a: exiled as it resolves)
    assert s.state.cards[bolt.id].zone == "p1:graveyard" and s.state.players["p2"].life == 37
    check(s)
    _run(s, seen, lambda s: s.state.cards[vortex.id].zone == "p1:graveyard" and not s.state.zones.get("stack") and s.state.rules.decision is None)
    assert s.state.turn.number == 3 and any("Rebound" in prompt for _, prompt in seen)  # (Alice's next upkeep)
    assert s.state.cards[vortex.id].zone == "p1:graveyard"  # (cast from exile: no rebound, 702.88a)
    assert s.state.cards[shock.id].zone == "p1:graveyard" and s.state.players["p2"].life == 35
    assert not any(kind == "manual_resolution" for kind, _ in seen)
    check(s)


def test_a_sentence_that_starts_with_a_keywords_word_is_not_a_keyword_only_spell():
    """Storm Seeker's only line is a sentence ("Storm Seeker deals damage to target player equal to the number of cards in that player's
    hand."): it is not resolved as a spell with nothing to do. (-- gaps F -- the ability splitter no longer reads it as the keyword storm
    either: it is that sentence, carried out, tests/test_rules_keyword_word_sentences.py.)"""
    from tests.fixtures.cards import card as make

    seeker = make("Storm Seeker", set_code="tst", number="SK1", mana_cost="{3}{G}", cmc=4.0, type_line="Instant",
                  oracle_text="Storm Seeker deals damage to target player equal to the number of cards in that player's hand.",
                  colors=["G"], color_identity=["G"], keywords=[])
    data = {**seeker, "faces": []}
    ch = printed_from_data(data)
    assert not scripts._keywords_only(ch)
    assert [a.kind for a in ch.abilities] == ["spell"]
